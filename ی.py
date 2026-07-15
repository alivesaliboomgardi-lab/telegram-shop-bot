"""
ربات فروش حوله و نخ
ورژن: 1.0
"""
import logging
import os
import json
from datetime import datetime
from typing import Optional, Dict, List
from telegram import Update, ReplyKeyboardMarkup, ReplyKeyboardRemove, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    filters,
    ContextTypes,
    ConversationHandler,
)
from telegram.request import HTTPXRequest
import httpx

# ============================================================
# تنظیمات اصلی
# ============================================================
class Config:
    TOKEN = "8688468202:AAF_xBhGkOjBNc47kqjbl5FgnlIyk6h4KEs"
    OWNER_ID = 233880219
    PROXY_URL = "http://65.109.137.68:28394"
    ORDERS_FILE = "orders.json"
    TIMEOUT = 60.0

# ============================================================
# محصولات
# ============================================================
class Products:
    """دسته‌بندی محصولات"""
    # حوله‌ها
    TOWELS = {
        "حوله پارچه ای": {"price": 0, "unit": "عدد", "description": "حوله با کیفیت عالی"},
        "حوله حریر": {"price": 0, "unit": "عدد", "description": "حوله نرم و لطیف"},
        "حوله پنبه ای": {"price": 0, "unit": "عدد", "description": "حوله ۱۰۰% پنبه"},
        "حوله سلولزی": {"price": 0, "unit": "عدد", "description": "حوله جذب بالا"},
        "حوله اسفنجی": {"price": 0, "unit": "عدد", "description": "حوله نرم و اسفنجی"},
        "حوله پاپیون": {"price": 0, "unit": "عدد", "description": "حوله طرح پاپیون"},
        "حوله ساحلی": {"price": 0, "unit": "عدد", "description": "حوله بزرگ ساحلی"},
        "حوله میکروفایبر": {"price": 0, "unit": "عدد", "description": "حوله میکروفایبر"},
    }
    # نخ‌ها
    YARNS = {
        "نخ پنبه ای": {"price": 0, "unit": "گرم", "description": "نخ مرغوب پنبه ای"},
        "نخ اکریلیک": {"price": 0, "unit": "گرم", "description": "نخ اکریلیک نرم"},
        "نخ پشم": {"price": 0, "unit": "گرم", "description": "نخ پشمی درجه یک"},
        "نخ پلی استر": {"price": 0, "unit": "گرم", "description": "نخ پلی استر مقاوم"},
        "نخ ابریشمی": {"price": 0, "unit": "گرم", "description": "نخ ابریشمی"},
        "نخ مخلوط": {"price": 0, "unit": "گرم", "description": "نخ ترکیبی"},
        "نخ ضخیم": {"price": 0, "unit": "گرم", "description": "نخ ضخیم برای بافت"},
        "نخ نازک": {"price": 0, "unit": "گرم", "description": "نخ نازک برای بافت"},
    }
    # چله‌ها
    CHALLEH = {
        "چله پنبه ای": {"price": 0, "unit": "عدد", "description": "چله پنبه ای مرغوب"},
        "چله حریر": {"price": 0, "unit": "عدد", "description": "چله حریر ظریف"},
        "چله میکروفایبر": {"price": 0, "unit": "عدد", "description": "چله میکروفایبر"},
        "چله ابریشمی": {"price": 0, "unit": "عدد", "description": "چله ابریشمی"},
        "چله پشم": {"price": 0, "unit": "عدد", "description": "چله پشمی"},
        "چله ترکیبی": {"price": 0, "unit": "عدد", "description": "چله ترکیبی"},
    }

    @classmethod
    def get_all_products(cls) -> Dict:
        """همه محصولات"""
        return {
            "حوله": cls.TOWELS,
            "نخ": cls.YARNS,
            "چله": cls.CHALLEH
        }

    @classmethod
    def get_category_names(cls) -> List[str]:
        """نام دسته‌بندی‌ها"""
        return list(cls.get_all_products().keys())

    @classmethod
    def get_products_by_category(cls, category: str) -> Dict:
        """دریافت محصولات یک دسته"""
        return cls.get_all_products().get(category, {})

    @classmethod
    def get_product_info(cls, category: str, product_name: str) -> Optional[Dict]:
        """دریافت اطلاعات یک محصول"""
        products = cls.get_products_by_category(category)
        return products.get(product_name)

    @classmethod
    def update_price(cls, category: str, product_name: str, price: int):
        """به‌روزرسانی قیمت محصول"""
        products = cls.get_products_by_category(category)
        if product_name in products:
            products[product_name]["price"] = price
            return True
        return False

# ============================================================
# تنظیمات لاگینگ
# ============================================================
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ============================================================
# حالت‌های مکالمه
# ============================================================
class States:
    MAIN_MENU = 0
    CATEGORY_SELECT = 1
    PRODUCT_SELECT = 2
    GET_PHONE = 3
    GET_DETAILS = 4
    CONFIRM_ORDER = 5

# ============================================================
# تنظیم پروکسی
# ============================================================
def setup_proxy() -> HTTPXRequest:
    try:
        http_client = httpx.AsyncClient(proxy=Config.PROXY_URL, timeout=Config.TIMEOUT)
        return HTTPXRequest(connection_pool_size=8, http_version="1.1", client=http_client)
    except:
        return HTTPXRequest(connection_pool_size=8, http_version="1.1")

REQUEST = setup_proxy()

# ============================================================
# کلاس مدیریت فایل
# ============================================================
class FileManager:
    @staticmethod
    def get_file_path() -> str:
        # در Railway، فایل‌ها در /tmp یا current directory ذخیره می‌شوند
        orders_folder = os.path.join(os.getcwd(), "orders")
        if not os.path.exists(orders_folder):
            os.makedirs(orders_folder)
        return os.path.join(orders_folder, Config.ORDERS_FILE)

    @classmethod
    def save_order(cls, order_data: Dict) -> bool:
        try:
            file_path = cls.get_file_path()
            orders = []
            if os.path.exists(file_path):
                with open(file_path, "r", encoding="utf-8") as file:
                    orders = json.load(file)
            order_data["id"] = len(orders) + 1
            order_data["timestamp"] = datetime.now().isoformat()
            orders.append(order_data)
            with open(file_path, "w", encoding="utf-8") as file:
                json.dump(orders, file, ensure_ascii=False, indent=2)
            return True
        except Exception as e:
            logger.error(f"❌ خطا در ذخیره سفارش: {e}")
            return False

    @classmethod
    def get_all_orders(cls) -> List[Dict]:
        try:
            file_path = cls.get_file_path()
            if os.path.exists(file_path):
                with open(file_path, "r", encoding="utf-8") as file:
                    return json.load(file)
            return []
        except:
            return []

# ============================================================
# کلاس مدیریت کیبورد
# ============================================================
class Keyboards:
    @staticmethod
    def main_menu() -> ReplyKeyboardMarkup:
        """منوی اصلی"""
        return ReplyKeyboardMarkup([
            ['🛒 خرید حوله'],
            ['🧶 خرید نخ'],
            ['📦 خرید چله'],
            ['📋 سبد خرید', '🔄 مشاهده سفارشات']
        ], resize_keyboard=True)

    @staticmethod
    def cancel_keyboard() -> ReplyKeyboardMarkup:
        """دکمه لغو"""
        return ReplyKeyboardMarkup([
            ['❌ لغو عملیات']
        ], resize_keyboard=True)

    @staticmethod
    def product_keyboard(products: Dict) -> InlineKeyboardMarkup:
        """کیبورد محصولات"""
        buttons = []
        for name, info in products.items():
            price_text = f"{info['price']:,}" if info['price'] > 0 else "نامشخص"
            buttons.append([
                InlineKeyboardButton(
                    f"{name} - {price_text} تومان",
                    callback_data=f"product_{name}"
                )
            ])
        buttons.append([
            InlineKeyboardButton("🔙 بازگشت", callback_data="back_to_categories")
        ])
        return InlineKeyboardMarkup(buttons)

    @staticmethod
    def category_keyboard() -> InlineKeyboardMarkup:
        """کیبورد دسته‌بندی"""
        return InlineKeyboardMarkup([
            [InlineKeyboardButton("🛒 حوله", callback_data="cat_حوله")],
            [InlineKeyboardButton("🧶 نخ", callback_data="cat_نخ")],
            [InlineKeyboardButton("📦 چله", callback_data="cat_چله")],
            [InlineKeyboardButton("🔙 بازگشت به منو", callback_data="back_to_main")]
        ])

# ============================================================
# کلاس اصلی ربات
# ============================================================
class ShopBot:
    def __init__(self):
        self.application = None
        self.user_cart = {}  # ذخیره سبد خرید کاربران

    def get_cart(self, user_id: int) -> List[Dict]:
        """دریافت سبد خرید کاربر"""
        return self.user_cart.get(str(user_id), [])

    def add_to_cart(self, user_id: int, category: str, product_name: str, quantity: int = 1):
        """افزودن به سبد خرید"""
        user_id_str = str(user_id)
        if user_id_str not in self.user_cart:
            self.user_cart[user_id_str] = []

        # بررسی وجود محصول در سبد
        for item in self.user_cart[user_id_str]:
            if item["name"] == product_name:
                item["quantity"] += quantity
                return

        self.user_cart[user_id_str].append({
            "category": category,
            "name": product_name,
            "quantity": quantity
        })

    def clear_cart(self, user_id: int):
        """پاک کردن سبد خرید"""
        self.user_cart[str(user_id)] = []

    async def _notify_owner(self, bot, order_data: Dict):
        """ارسال اعلان به صاحب ربات"""
        try:
            products_text = "\n".join([
                f" • {item['name']} x{item['quantity']}"
                for item in order_data.get('items', [])
            ])
            message = f"""
🛑 **سفارش جدید!** 🛑
👤 **نام:** {order_data.get('name', 'نامشخص')}
📱 **شماره:** {order_data.get('phone', 'نامشخص')}
🆔 **آی‌دی:** {order_data.get('user_id', 'نامشخص')}
📦 **محصولات سفارش:**
{products_text}
📅 **زمان:** {datetime.now().strftime('%Y/%m/%d - %H:%M:%S')}
📊 **تعداد کل سفارشات:** {len(FileManager.get_all_orders())}
"""
            await bot.send_message(
                chat_id=Config.OWNER_ID,
                text=message,
                parse_mode='Markdown'
            )
            logger.info("✅ اعلان به صاحب ربات ارسال شد!")
        except Exception as e:
            logger.error(f"❌ خطا در ارسال اعلان: {e}")

    # ============================================================
    # هندلرها
    # ============================================================
    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
        """دستور /start"""
        await update.message.reply_text(
            "🛍️ **به فروشگاه حوله و نخ خوش آمدید!**\n\n"
            "📌 **راهنما:**\n"
            "از منوی زیر دسته‌بندی مورد نظر را انتخاب کنید.\n"
            "🛒 حوله\n"
            "🧶 نخ\n"
            "📦 چله\n\n"
            "🔹 برای مشاهده سبد خرید روی گزینه مربوطه کلیک کنید.",
            parse_mode='Markdown',
            reply_markup=Keyboards.main_menu()
        )
        return States.MAIN_MENU

    async def category_select(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
        """انتخاب دسته‌بندی"""
        text = update.message.text
        category_map = {
            '🛒 خرید حوله': 'حوله',
            '🧶 خرید نخ': 'نخ',
            '📦 خرید چله': 'چله'
        }

        if text in category_map:
            category = category_map[text]
            context.user_data['category'] = category
            products = Products.get_products_by_category(category)
            await update.message.reply_text(
                f"📦 **محصولات {category}:**\nلطفاً یکی از محصولات زیر را انتخاب کنید:",
                parse_mode='Markdown',
                reply_markup=Keyboards.product_keyboard(products)
            )
            return States.PRODUCT_SELECT

        elif text == '📋 سبد خرید':
            cart = self.get_cart(update.effective_user.id)
            if cart:
                text = "🛒 **سبد خرید شما:**\n\n"
                total = 0
                for item in cart:
                    product_info = Products.get_product_info(item['category'], item['name'])
                    price = product_info.get('price', 0) if product_info else 0
                    item_total = price * item['quantity']
                    total += item_total
                    text += f"• {item['name']} x{item['quantity']} = {item_total:,} تومان\n"
                text += f"\n💰 **جمع کل:** {total:,} تومان"
                text += "\n\n📝 برای ثبت سفارش شماره خود را ارسال کنید:"
                await update.message.reply_text(
                    text,
                    parse_mode='Markdown',
                    reply_markup=Keyboards.cancel_keyboard()
                )
                return States.GET_PHONE
            else:
                await update.message.reply_text(
                    "🛒 سبد خرید شما خالی است!",
                    reply_markup=Keyboards.main_menu()
                )
                return States.MAIN_MENU

        elif text == '🔄 مشاهده سفارشات':
            orders = FileManager.get_all_orders()
            if orders:
                text = "📋 **سفارشات قبلی شما:**\n\n"
                user_orders = [o for o in orders if o.get('user_id') == update.effective_user.id]
                if user_orders:
                    for order in user_orders[-5:]:
                        items = "\n".join([
                            f" • {item['name']} x{item['quantity']}"
                            for item in order.get('items', [])
                        ])
                        text += f"📅 {order.get('timestamp', '')[:10]}\n{items}\n\n"
                else:
                    text = "شما هنوز سفارشی ثبت نکرده‌اید."
            else:
                text = "شما هنوز سفارشی ثبت نکرده‌اید."
            await update.message.reply_text(
                text,
                parse_mode='Markdown',
                reply_markup=Keyboards.main_menu()
            )
            return States.MAIN_MENU

        elif text == '❌ لغو عملیات':
            await update.message.reply_text(
                "عملیات لغو شد.",
                reply_markup=Keyboards.main_menu()
            )
            return States.MAIN_MENU

        else:
            await update.message.reply_text(
                "❌ لطفاً یکی از گزینه‌های منو را انتخاب کنید.",
                reply_markup=Keyboards.main_menu()
            )
            return States.MAIN_MENU

    async def product_select(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
        """انتخاب محصول"""
        query = update.callback_query
        await query.answer()

        if query.data == "back_to_categories":
            await query.edit_message_text(
                "📦 **دسته‌بندی محصولات:**\nلطفاً دسته مورد نظر را انتخاب کنید:",
                parse_mode='Markdown',
                reply_markup=Keyboards.category_keyboard()
            )
            return States.CATEGORY_SELECT

        if query.data.startswith("product_"):
            product_name = query.data.replace("product_", "")
            category = context.user_data.get('category', 'حوله')
            product_info = Products.get_product_info(category, product_name)

            if product_info:
                # افزودن به سبد خرید
                self.add_to_cart(update.effective_user.id, category, product_name)
                await query.edit_message_text(
                    f"✅ **{product_name}** به سبد خرید اضافه شد!\n\n"
                    f"💰 قیمت: {product_info['price']:,} تومان\n"
                    f"📦 واحد: {product_info['unit']}\n"
                    f"📝 توضیحات: {product_info['description']}\n\n"
                    "برای ادامه خرید از منوی اصلی استفاده کنید.",
                    parse_mode='Markdown',
                    reply_markup=Keyboards.main_menu()
                )
                return States.MAIN_MENU

        return States.MAIN_MENU

    async def receive_phone(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
        """دریافت شماره و ثبت سفارش"""
        if update.message.text == '❌ لغو عملیات':
            self.clear_cart(update.effective_user.id)
            await update.message.reply_text(
                "عملیات لغو شد.",
                reply_markup=Keyboards.main_menu()
            )
            return States.MAIN_MENU

        phone = update.message.text
        user_id = update.effective_user.id
        user_name = update.effective_user.full_name
        cart = self.get_cart(user_id)

        if not cart:
            await update.message.reply_text(
                "🛒 سبد خرید شما خالی است!",
                reply_markup=Keyboards.main_menu()
            )
            return States.MAIN_MENU

        # آماده‌سازی داده سفارش
        order_data = {
            "user_id": user_id,
            "name": user_name,
            "phone": phone,
            "items": cart.copy(),
            "date": datetime.now().strftime("%Y/%m/%d"),
            "time": datetime.now().strftime("%H:%M:%S")
        }

        # ذخیره سفارش
        if FileManager.save_order(order_data):
            self.clear_cart(user_id)
            await update.message.reply_text(
                f"✅ **سفارش شما با موفقیت ثبت شد!**\n\n"
                f"👤 {user_name} عزیز\n"
                f"📱 شماره: {phone}\n"
                f"📦 تعداد اقلام: {len(order_data['items'])}\n\n"
                f"📌 تیم ما به زودی با شما تماس خواهد گرفت.\n"
                f"🙏 از اعتماد شما سپاسگزاریم!",
                parse_mode='Markdown',
                reply_markup=Keyboards.main_menu()
            )
            # ارسال اعلان به صاحب ربات
            await self._notify_owner(update.get_bot(), order_data)
        else:
            await update.message.reply_text(
                "❌ متأسفانه خطایی در ثبت سفارش رخ داد. لطفاً مجدداً تلاش کنید.",
                reply_markup=Keyboards.main_menu()
            )

        return States.MAIN_MENU

    async def cancel(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
        """لغو عملیات"""
        self.clear_cart(update.effective_user.id)
        await update.message.reply_text(
            "❌ عملیات لغو شد.",
            reply_markup=Keyboards.main_menu()
        )
        return States.MAIN_MENU

    # ============================================================
    # راه‌اندازی
    # ============================================================
    def _setup_handlers(self):
        """تنظیم هندلرها"""
        conv_handler = ConversationHandler(
            entry_points=[
                CommandHandler("start", self.start),
                MessageHandler(filters.Regex("^(🛒 خرید حوله|🧶 خرید نخ|📦 خرید چله|📋 سبد خرید|🔄 مشاهده سفارشات)$"), self.category_select)
            ],
            states={
                States.MAIN_MENU: [
                    MessageHandler(filters.Regex("^(🛒 خرید حوله|🧶 خرید نخ|📦 خرید چله|📋 سبد خرید|🔄 مشاهده سفارشات)$"), self.category_select)
                ],
                States.CATEGORY_SELECT: [
                    CallbackQueryHandler(self.product_select)
                ],
                States.PRODUCT_SELECT: [
                    CallbackQueryHandler(self.product_select)
                ],
                States.GET_PHONE: [
                    MessageHandler(filters.TEXT & ~filters.COMMAND, self.receive_phone)
                ],
            },
            fallbacks=[
                CommandHandler("cancel", self.cancel),
                MessageHandler(filters.Regex("^❌ لغو عملیات$"), self.cancel)
            ],
        )
        self.application.add_handler(conv_handler)

    def run(self):
        try:
            self.application = Application.builder() \
                .token(Config.TOKEN) \
                .request(REQUEST) \
                .build()
            self._setup_handlers()
            logger.info("🚀 ربات فروش حوله و نخ روشن شد...")
            logger.info("=" * 50)
            self.application.run_polling()
        except Exception as e:
            logger.error(f"❌ خطا: {e}")

# ============================================================
# اجرا
# ============================================================
if __name__ == "__main__":
    bot = ShopBot()
    bot.run()

