from django.shortcuts import render, get_object_or_404, redirect
from .models import Product, Order, RefundRequest
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from support.models import Conversation


def _get_cart(request):
    cart = request.session.setdefault("cart", {})
    return cart


def _save_cart(request, cart):
    request.session["cart"] = cart
    request.session.modified = True


def cart_count(request):
    return sum(_get_cart(request).values())


@login_required
def store(request):
    products = Product.objects.filter(in_stock=True)
    cart = _get_cart(request)
    for product in products:
        product.cart_qty = cart.get(str(product.id), 0)
    return render(request, "store.html", {"products": products})


@login_required
def cart_view(request):
    cart = _get_cart(request)
    items = []
    total = 0
    for pid, qty in cart.items():
        product = Product.objects.filter(id=pid).first()
        if not product:
            continue
        line_total = product.price * qty
        total += line_total
        items.append({
            "product": product,
            "qty": qty,
            "line_total": line_total,
        })
    return render(request, "cart.html", {"items": items, "total": total})


@login_required
def add_to_cart(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    qty = int(request.POST.get("qty", 1))
    if qty < 1:
        qty = 1
    cart = _get_cart(request)
    cart[str(product.id)] = cart.get(str(product.id), 0) + qty
    _save_cart(request, cart)
    return redirect(request.POST.get("next") or "cart_view")


@login_required
def update_cart(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    qty = int(request.POST.get("qty", 1))
    cart = _get_cart(request)
    if qty > 0:
        cart[str(product.id)] = qty
    else:
        cart.pop(str(product.id), None)
    _save_cart(request, cart)
    return redirect("cart_view")


@login_required
def remove_from_cart(request, product_id):
    cart = _get_cart(request)
    cart.pop(str(product_id), None)
    _save_cart(request, cart)
    return redirect("cart_view")


@login_required
def checkout(request):
    cart = _get_cart(request)
    if not cart:
        return redirect("cart_view")

    created = 0
    for pid, qty in cart.items():
        product = Product.objects.filter(id=pid).first()
        if not product or qty < 1:
            continue
        product_name = product.name
        if qty > 1:
            product_name = f"{product.name} (Qty {qty})"
        Order.objects.create(
            user=request.user,
            product=product,
            product_name=product_name,
            amount=product.price * qty,
            status="pending",
            created_at=timezone.now(),
        )
        created += 1

    request.session["cart"] = {}
    request.session.modified = True

    if created == 1:
        order = Order.objects.filter(user=request.user).order_by("-id").first()
        request.session["placed_order_id"] = order.id
    else:
        request.session["placed_order_id"] = None
    return redirect("orders_list")


@login_required
def orders_list(request):
    orders = Order.objects.filter(user=request.user)
    context = {
        'orders': orders,
        'placed_order_id': request.session.pop("placed_order_id", None),
    }
    return render(request, 'orders_list.html', context)


def order_detail(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)

    # get refund history for this order
    refunds = RefundRequest.objects.filter(order=order)

    try:
        conversation = Conversation.objects.get(user=request.user, order=order)
        previous_messages = conversation.messages.order_by("created_at")
    except Conversation.DoesNotExist:
        conversation = None
        previous_messages = []

    context = {
        'order': order,
        'refunds': refunds,
        "conversation": conversation,
        "previous_messages": previous_messages,
    }
    return render(request, "order_detail.html", context)