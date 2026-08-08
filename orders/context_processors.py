def cart_context(request):
    cart = request.session.get("cart", {}) if hasattr(request, "session") else {}
    return {
        "cart_count": sum(cart.values()),
    }