from aiogram import Bot,Dispatcher,F
from aiogram.types import Message,ReplyKeyboardMarkup,KeyboardButton,InlineKeyboardMarkup,InlineKeyboardButton,CallbackQuery,FSInputFile
from aiogram.filters import Command
from aiogram.fsm.state import State,StatesGroup
from aiogram.fsm.context import FSMContext
import asyncio
from sqlalchemy import Column, Integer, String, Float, Boolean, ForeignKey, DateTime,create_engine,BigInteger
from sqlalchemy.orm import declarative_base, relationship,sessionmaker,joinedload
from datetime import datetime


import os
from dotenv import load_dotenv
load_dotenv()

tg_token = os.getenv('BOT_TOKEN')
groq_api = os.getenv('GROQ_API')
admin_api = os.getenv('ADMIN')
admin = int(admin_api)


from groq import Groq
groq_client = Groq(api_key=groq_api)

dp = Dispatcher()
bot = Bot(token=tg_token)

Base = declarative_base()


db_url = "postgresql://postgres:716332255pbs@localhost:5432/dastras"
engine = create_engine(db_url)
Session = sessionmaker(bind=engine)
session = Session()


class Register(StatesGroup):
    fullname = State()


class OrderAddressStates(StatesGroup):
    waiting_for_address = State()



class AdminStates(StatesGroup):
    add_category = State()
    add_product_name = State()
    add_product_price = State()
    add_product_description = State() 
    add_product_photo = State()
    add_product_category = State()


class User(Base):
    __tablename__ = "users"


    id = Column(BigInteger, primary_key=True) 
    username = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    orders = relationship("Order", back_populates="user")
    cart_items = relationship("Cart", back_populates="user")


class Category(Base):
    __tablename__ = "categories"

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    description = Column(String, nullable=True)

    products = relationship("Product", back_populates="category")


class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    description = Column(String, nullable=True)
    price = Column(Float, nullable=False)
    photo = Column(String(120))
    category_id = Column(Integer, ForeignKey("categories.id"))

    category = relationship("Category", back_populates="products")
    order_items = relationship("OrderItem", back_populates="product")
    cart_items = relationship("Cart", back_populates="product")


class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True)
    user_id = Column(BigInteger, ForeignKey("users.id"))
    total_price = Column(Float, default=0)
    status = Column(String, default="new") 
    address = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.now)

    user = relationship("User", back_populates="orders")
    items = relationship("OrderItem", back_populates="order")


class OrderItem(Base):
    __tablename__ = "order_items"

    id = Column(Integer, primary_key=True)
    order_id = Column(Integer, ForeignKey("orders.id"))
    product_id = Column(Integer, ForeignKey("products.id"))
    quantity = Column(Integer, default=1)
    price = Column(Float, nullable=False) 

    order = relationship("Order", back_populates="items")
    product = relationship("Product", back_populates="order_items")



class Cart(Base):
    __tablename__ = "cart"

    id = Column(Integer, primary_key=True)
    user_id = Column(BigInteger, ForeignKey("users.id"))
    product_id = Column(Integer, ForeignKey("products.id"))
    quantity = Column(Integer, default=1)

    user = relationship("User", back_populates="cart_items")
    product = relationship("Product", back_populates="cart_items")



Base.metadata.create_all(engine)


def main_menu():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text='🍔 Меню'), KeyboardButton(text='🛒 Сабад')],
            [KeyboardButton(text='📦 Фармоишҳои ман'), KeyboardButton(text='📞 Тамос')],
            [KeyboardButton(text='👑 adminpanel'), KeyboardButton(text='❌ Cancel')],
        ],
        resize_keyboard=True
    )
def cancel_button():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text='❌ Cancel')]
        ], resize_keyboard=True
    )
@dp.message(F.text == '❌ Cancel')
async def cancel_action(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("🚫 Action canceled. Returning to main menu.", reply_markup=main_menu())



@dp.message(Command("start"))
async def start(message:Message):
    try:
        date = session.query(User).filter_by(id=message.from_user.id).first()
        if not date:
            data = User(id = message.from_user.id,username = message.from_user.username)
            session.add(data)
            session.commit()
    except Exception as e:
        print(e)
    await message.answer("Salom",reply_markup=main_menu())





@dp.message(F.text == "🍔 Меню")
async def show_categories(message: Message):
    cats = session.query(Category).all()
    if not cats:
        await message.answer("Категорияҳо ҳоло вуҷуд надоранд ❌")
        return
    keyboard = InlineKeyboardMarkup(
                inline_keyboard=[
                    [InlineKeyboardButton(
                        text=f'{i.name}',callback_data=f'category_{i.id}'
                    )]
                    for i in cats
                ]
            )
    await message.answer("Лутфан категорияро интихоб кунед:", reply_markup=keyboard)


@dp.callback_query(F.data.startswith("category_"))
async def show_products(call: CallbackQuery):
    category_id = int(call.data.split("_")[1])
    category = session.query(Category).filter_by(id=category_id).first()
    if not category:
        await call.message.answer("❌ Категория ёфт нашуд.")
        return
    if not category.products:
        await call.message.edit_text(f"Дар категория '{category.name}' ҳеҷ маҳсулот вуҷуд надорад ❌")
        return
    keyboard = InlineKeyboardMarkup(
                inline_keyboard=[
                    [InlineKeyboardButton(
                        text=f'{i.name} {i.price} сомонӣ',callback_data=f'product_{i.id}'
                    )]
                    for i in category.products
                ]
            )


    await call.message.edit_text(
        f"Маҳсулотҳои категория '{category.name}':",
        reply_markup=keyboard
    )



@dp.callback_query(F.data.startswith("product_"))
async def gadget_details(call: CallbackQuery):
    product_id = int(call.data.split("_")[1]) 
    product = session.query(Product).filter_by(id=product_id).first()
    photo = product.photo
    if not product:
        await call.message.answer("")
        return
    text = f"Ном: {product.name} \n\nНарх: {product.price} сомонӣ\nМаълумот: {product.description}\n"
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="✅ Ба корзина", callback_data=f"order_{product.id}")]
            ]
        )
    await call.message.answer_photo(photo, caption=text, reply_markup=kb)


@dp.callback_query(F.data.startswith("order_"))
async def add_to_cart(call: CallbackQuery):
    user = session.query(User).filter_by(id = call.from_user.id).first()
    if not user:
        await call.message.answer("Шумо ҳоло аз қайд нагузаштаед \nБарои харид кардан аввал аз қайд гузаред",reply_markup=main_menu())
        return
    user_id = call.from_user.id
    product_id = int(call.data.split("_")[1]) 
    product = session.query(Product).filter_by(id=product_id).first()
    if not product:
        await call.message.answer("❌ Маҳсулот ёфт нашуд")
        return
    cart_item = session.query(Cart).filter_by(user_id=user_id, product_id=product_id).first()
    if cart_item:
        cart_item.quantity += 1
    else:
        cart_item = Cart(user_id=user_id, product_id=product_id, quantity=1)
        session.add(cart_item)
    session.commit()
    await call.answer("✅ Маҳсулот ба сабад илова шуд", show_alert=True)





@dp.message(F.text == "🛒 Сабад")
async def show_cart(message: Message):
    user_id = message.from_user.id
    cart_items = session.query(Cart).options(joinedload(Cart.product)).filter_by(user_id=user_id).all()

    if not cart_items:
        await message.answer("Сабад холӣ аст ❌")
        return

    text = "🛒 Маҳсулотҳои сабад:\n\n"
    total = 0
    keyboard = InlineKeyboardMarkup(inline_keyboard=[])

    for item in cart_items:
        subtotal = item.quantity * item.product.price
        total += subtotal
        text += f"{item.product.name} — {item.quantity} × {item.product.price} = {subtotal} сомонӣ\n"
        keyboard.inline_keyboard.append([InlineKeyboardButton(
            text=f"❌ {item.product.name}-ро нест кунед",
            callback_data=f"remove_{item.product.id}"
        )])

    text += f"\n💰 Ҳамагӣ: {total} сомонӣ"
    keyboard.inline_keyboard.append([InlineKeyboardButton(text="✅ Фармоиш додан", callback_data="make_order")])
    await message.answer(text, reply_markup=keyboard)


# Нест кардани маҳсулот аз сабад
@dp.callback_query(F.data.startswith("remove_"))
async def remove_from_cart(call: CallbackQuery):
    product_id = int(call.data.split("_")[1])
    cart_item = session.query(Cart).options(joinedload(Cart.product)).filter_by(
        user_id=call.from_user.id,
        product_id=product_id
    ).first()

    if cart_item:
        product_name = cart_item.product.name
        session.delete(cart_item)
        session.commit()
        await call.answer(f"✅ {product_name} аз сабад нест шуд", show_alert=True)
        await show_cart(call.message)
    else:
        await call.answer("❌ Маҳсулот дар сабад нест", show_alert=True)




# Сохтани фармоиш ва пурсидани адрес
@dp.callback_query(F.data == "make_order")
async def ask_for_address(call: CallbackQuery, state: FSMContext):
    user_id = call.from_user.id
    cart_items = session.query(Cart).options(joinedload(Cart.product)).filter_by(user_id=user_id).all()

    if not cart_items:
        await call.answer("Сабад холӣ аст ❌", show_alert=True)
        return

    total = sum(item.quantity * item.product.price for item in cart_items)
    
    # Сохтани фармоиш бо address=None ва status="new"
    new_order = Order(user_id=user_id, total_price=total, status="new", address=None)
    session.add(new_order)
    session.commit()

    # Сабти молҳо дар order_items ва холӣ кардани сабад
    for item in cart_items:
        order_item = OrderItem(
            order_id=new_order.id,
            product_id=item.product_id,
            quantity=item.quantity,
            price=item.product.price
        )
        session.add(order_item)
        session.delete(item)
    session.commit()

    await state.update_data(order_id=new_order.id)
    await state.set_state(OrderAddressStates.waiting_for_address)
    await call.message.answer("Лутфан адреси худро ворид кунед:")




# Қабул кардани адрес ва сабт кардани он ба orders
@dp.message(OrderAddressStates.waiting_for_address)
async def receive_address(message: Message, state: FSMContext):
    data = await state.get_data()
    order_id = data.get("order_id")
    order = session.query(Order).filter_by(id=order_id).first()
    if not order:
        await message.answer("Фармоиш ёфт нашуд ❌")
        await state.clear()
        return

    # Сабти адрес
    order.address = message.text
    session.commit()
    await state.clear()
    await message.answer(
        f"✅ Фармоиши шумо бо маблағи {order.total_price} сомонӣ қабул шуд!\nАдрес: {order.address}"
    )






@dp.message(F.text == "📦 Фармоишҳои ман")
async def my_orders(message: Message):
    user_id = message.from_user.id
    orders = session.query(Order).options(joinedload(Order.items).joinedload(OrderItem.product)).filter(
        Order.user_id == user_id,
        Order.status == "new"
    ).order_by(Order.created_at.desc()).all()

    if not orders:
        await message.answer("Шумо ҳоло ҳеҷ фармоише надоред ❌")
        return

    for order in orders:
        text = f"📦 Фармоиш №{order.id}\n"
        text += f"Сохта шуд: {order.created_at.strftime('%d-%m-%Y %H:%M')}\n\n"
        total = 0
        for item in order.items:
            subtotal = item.quantity * item.price
            total += subtotal
            text += f"{item.product.name} — {item.quantity} × {item.price} = {subtotal} сомонӣ\n"
        text += f"\n💰 Ҳамагӣ: {total} сомонӣ"

        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="❌ Бекор кардан", callback_data=f"cancel_order_{order.id}"),
                InlineKeyboardButton(text="✅ Фармоишро гирифтам", callback_data=f"confirm_order_{order.id}")
            ]
        ])

        await message.answer(text, reply_markup=keyboard)


@dp.callback_query(F.data.startswith("cancel_order_"))
async def cancel_order(call: CallbackQuery):
    order_id = int(call.data.split("_")[2])
    order = session.query(Order).filter_by(id=order_id).first()
    if not order:
        await call.answer("Фармоиш ёфт нашуд ❌", show_alert=True)
        return
    order.status = "canceled"
    session.commit()

    await call.answer("✅ Фармоиш бекор карда шуд", show_alert=True)
    await call.message.edit_text(f"Фармоиши №{order.id} бекор карда шуд ❌")


@dp.callback_query(F.data.startswith("confirm_order_"))
async def confirm_order(call: CallbackQuery):
    order_id = int(call.data.split("_")[2])
    order = session.query(Order).filter_by(id=order_id).first()
    if not order:
        await call.answer("Фармоиш ёфт нашуд ❌", show_alert=True)
        return

    order.status = "received"
    session.commit()

    await call.answer("✅ Шумо фармоишро гирифтед", show_alert=True)

    await call.message.edit_text(f"Фармоиши №{order.id} тасдиқ шуд ✅")



@dp.message(F.text == '📞 Тамос')
async def tamos(message:Message):
    await message.answer(f'Ҳангоми руй омадани ягон мушкили ба админ муроҷиат кунед:\n\n👨‍💻 Личкаи админ: @pbs007\n📱 Номери админ: +992111153000 ')





















@dp.message(F.text == "👑 adminpanel")
async def adminpanel(message: Message):
    if message.from_user.id != admin:
        await message.answer("Дастрасӣ манъ аст ❌")
        return

    markup = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text='📊 Резултат'), KeyboardButton(text='📦 Фармоишҳои нав')],
            [KeyboardButton(text='🆕 Маҳсулоти нав'), KeyboardButton(text='➕ Категория нав')],
            [KeyboardButton(text='Реклама гузоштан')],
            [KeyboardButton(text='❌ Cancel')]
        ],
        resize_keyboard=True
    )
    await message.answer('👑 AdminPanel', reply_markup=markup)







async def send_to_user(user_id: int, text: str):
    try:
        await bot.send_message(chat_id=user_id, text=text)
    except Exception as e:
        print(f"Натавонистем ба {user_id} паём фиристем: {e}")
async def broadcast_message(text: str):
    users = session.query(User).all()
    for user in users:
        await send_to_user(user.id, text)
        await asyncio.sleep(0.05) 
class AdminStatess(StatesGroup):
    broadcast = State()  
@dp.message(F.text == "Реклама гузоштан")
async def start_broadcast(message: Message, state: FSMContext):
    print(message.from_user.id)
    if not message.from_user.id == admin:
        await message.answer("Дастрасӣ манъ аст ❌")
        return
    await state.set_state(AdminStatess.broadcast)
    await message.answer("Лутфан матни паёми рекламаатонро ворид кунед:")

@dp.message(AdminStatess.broadcast)
async def handle_broadcast(message: Message, state: FSMContext):
    text = message.text
    await broadcast_message(text)
    await message.answer("✅ Паём ба ҳамаи истифодабарандагон фиристода шуд")
    await state.clear()



@dp.message(F.text == "📦 Фармоишҳои нав")
async def admin_new_orders(message: Message):
    if message.from_user.id != admin:
        await message.answer("Дастрасӣ манъ аст ❌")
        return

    # Танҳо фармоишҳои нав, бо молҳо ва адрес
    orders = session.query(Order).options(
        joinedload(Order.items).joinedload(OrderItem.product),
        joinedload(Order.user)
    ).filter(Order.status == "new").order_by(Order.created_at.asc()).all()

    if not orders:
        await message.answer("Ҳеҷ фармоиши нав вуҷуд надорад ✅")
        return

    for order in orders:
        text = f"📦 Фармоиш №{order.id}\n"
        text += f"Корбар: @{order.user.username if order.user.username else order.user.id}\n"
        text += f"Сохта шуд: {order.created_at.strftime('%d-%m-%Y %H:%M')}\n"
        text += f"Адрес: {order.address}\n\n"  # ИН ҷо адрес нишон дода мешавад
        total = 0
        for item in order.items:
            subtotal = item.quantity * item.price
            total += subtotal
            text += f"{item.product.name} — {item.quantity} × {item.price} = {subtotal} сомонӣ\n"
        text += f"\n💰 Ҳамагӣ: {total} сомонӣ"

        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🚚 Даставка шуд", callback_data=f"deliver_order_{order.id}")]
        ])

        await message.answer(text, reply_markup=keyboard)




@dp.callback_query(F.data.startswith("deliver_order_"))
async def deliver_order(call: CallbackQuery):
    if call.from_user.id != admin:
        await call.answer("Дастрасӣ манъ аст ❌", show_alert=True)
        return
    order_id = int(call.data.split("_")[2])
    order = session.query(Order).filter_by(id=order_id).first()
    await call.answer("✅ Фармоиш ба даставка дода шуд", show_alert=True)
    await call.message.edit_text(f"📦 Фармоиш №{order.id} — даставка шуд ✅")








@dp.message(F.text == "📊 Резултат")
async def stats(message: Message):
    if message.from_user.id != admin:
        await message.answer("Дастрасӣ манъ аст ❌")
        return

    total_users = session.query(User).count()
    total_orders = session.query(Order).count()
    total_revenue = session.query(Order).filter(Order.status != "new").all()
    revenue = sum(order.total_price for order in total_revenue)

    new_orders = session.query(Order).filter(Order.status == "new").count()
    received_orders = session.query(Order).filter(Order.status == "received").count()
    canceled_orders = session.query(Order).filter(Order.status == "canceled").count()

    stats_text = (
        f"📊 Статистикаи супермаркет:\n\n"
        f"👥 Ҳамагӣ корбарон: {total_users}\n"
        f"📦 Ҳамагӣ фармоишҳо: {total_orders}\n"
        f"💰 Даромад: {revenue} сомонӣ\n\n"
        f"🆕 Фармоишҳои нав: {new_orders}\n"
        f"✅ Фармоишҳои гирифташуда: {received_orders}\n"
        f"❌ Фармоишҳои бекоршуда: {canceled_orders}"
    )

    await message.answer(stats_text)



@dp.message(F.text== "➕ Категория нав" )
async def add_category_cmd(message: Message, state: FSMContext):
    if message.from_user.id != admin:
        await message.answer("Дастрасӣ манъ аст ❌")
        return
    await state.set_state(AdminStates.add_category)
    await message.answer("Номи категорияро ворид кунед:",reply_markup=cancel_button())

@dp.message(AdminStates.add_category)
async def add_category(message: Message, state: FSMContext):
    category_name = message.text.strip()
    new_cat = Category(name=category_name)
    session.add(new_cat)
    session.commit()
    session.close()
    await state.clear()
    await message.answer(f"Категория '{category_name}' эҷод шуд ✅",reply_markup=main_menu())




@dp.message(F.text == "🆕 Маҳсулоти нав")
async def add_product_cmd(message: Message, state: FSMContext):
    if message.from_user.id != admin:
        await message.answer("Дастрасӣ манъ ❌")
        return
    await state.set_state(AdminStates.add_product_name)
    await message.answer("Номи маҳсулотро ворид кунед:",reply_markup=cancel_button())

@dp.message(AdminStates.add_product_name)
async def product_name(message: Message, state: FSMContext):
    await state.update_data(name=message.text)
    await state.set_state(AdminStates.add_product_photo)
    await message.answer("Расмашро ворид кунед:")


@dp.message(AdminStates.add_product_photo)
async def product_name(message: Message, state: FSMContext):
    file_id  = message.photo[-1].file_id
    await state.update_data(photo=file_id)
    await state.set_state(AdminStates.add_product_price)
    await message.answer("Нархро ворид кунед (бо сомонӣ):")


@dp.message(AdminStates.add_product_price)
async def product_price(message: Message, state: FSMContext):
    await state.update_data(price=float(message.text)) 
    await state.set_state(AdminStates.add_product_description)
    await message.answer("Тафсилоти маҳсулотро ворид кунед (ё /skip барои гузашт):")

@dp.message(AdminStates.add_product_description)
async def product_description(message: Message, state: FSMContext):
    desc = message.text
    if desc == "/skip":
        desc = None
    await state.update_data(description=desc)
    cats = session.query(Category).all()
    if not cats:
        await message.answer("Категорияҳо ҳоло вуҷуд надоранд ❌\nАввал категорияро бо  /add_category  эҷод кунед.",reply_markup=main_menu())
        return
    keyboard_buttons = []
    row = []
    for i, c in enumerate(cats, start=1):
        row.append(KeyboardButton(text=c.name))
        if i % 2 == 0:  
            keyboard_buttons.append(row)
            row = []
    if row: 
        keyboard_buttons.append(row)
    keyboard_buttons.append([KeyboardButton(text='❌ Cancel')])
    keyboard = ReplyKeyboardMarkup(
        keyboard=keyboard_buttons,
        resize_keyboard=True
    )
    await state.set_state(AdminStates.add_product_category)
    await message.answer("Категорияро интихоб кунед:", reply_markup=keyboard)
    session.close()

@dp.message(AdminStates.add_product_category)
async def product_category(message: Message, state: FSMContext):
    category_name = message.text
    cat = session.query(Category).filter(Category.name == category_name).first()
    if not cat:
        await message.answer("Категория ёфт нашуд ❌",reply_markup=main_menu())
        session.close()
        return
    data = await state.get_data()
    new_product = Product(
        name=data["name"],
        price=data["price"],
        description = data["description"],
        photo = data["photo"],
        category_id=cat.id
    )
    session.add(new_product)
    session.commit()
    session.close()
    await state.clear()
    await message.answer(f"Маҳсулот '{data['name']}' бо нархи {data['price']} сомонӣ ба категория '{category_name}' илова шуд ✅",reply_markup=main_menu())


@dp.message(F.text == '📞 Тамос')
async def tamos(message:Message):
    await message.answer(f'Ҳангоми руй омадани ягон мушкили ба админ муроҷиат кунед:\n\n👨‍💻 Личкаи админ: @pbs007\n📱 Номери админ: +992111153000 ')



@dp.message()
async def ai_chat(message:Message):
    try:
        ss = session.query(Product).all()
        text = ""
        for i in ss:
            text += f'{i.name} номи маҳсулотҳо мебошад {i.price} нархи ҳамин маҳсулот мебошад'

        promt = f"""ту ёрдамчии супермакркети дастрас мебоши ва вазифаи ту ба одам ҷавоб додан оид ба нархҳои продукта {text} ҳисоб китоб мекуни
        фақат дар бораи магазин ҷавоб медиҳи ба дигар саволҳо ҷавоб надеҳ ҳамаи маҳсулотҳоро бо нархҳояш ту бояд дони ва фақат ба забони тоҷики дағал накарда ҷавоб деҳ 
        забони асосии ту забони тоҷики аст ва ту боз агар истифодабаранда пурсад бо забони англиси ва русиҳам ҷавоб деҳ дар суханон гуфтаад хушру ҷавоб деҳ ғалат накун фақат дар бораи магазин ҷавоб деҳ ба дигар савол ҷавоб 
        додан ҳақ надори онҳое ки ба ту савол медиҳанд ба онҳо бо эҳтиром суханро бо миҷози муҳтарам сар кун
        """
        
        
        chat_completion = groq_client.chat.completions.create(
            messages=[
                {"role": "system","content": promt},
                {"role": "user","content": message.text}
            ],
            model="llama-3.3-70b-versatile"
        )
        ai_answer = chat_completion.choices[0].message.content
        await message.answer(ai_answer)
        print(message.text)
        print(ai_answer)
    except Exception as e:
        print(e)



async def main():
    print("bot start")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
