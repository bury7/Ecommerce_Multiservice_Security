from uuid import UUID

from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpRequest, HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from shop.models import DemoPayment, Order
from shop.services import orders, payments, simulator


@require_http_methods(["GET", "POST"])
@never_cache
@login_required
def demo_payment(request: HttpRequest) -> HttpResponse:
    try:
        reference = UUID(request.GET.get("sid", ""))
    except ValueError:
        raise Http404 from None
    order = get_object_or_404(Order, user=request.user, payment_ref=str(reference))
    orders.refresh(order)
    if order.status != Order.Status.PENDING:
        return redirect("order", order_id=order.pk)
    payment = get_object_or_404(
        DemoPayment, reference=reference, external_id=payments.external_id(order)
    )
    if request.method == "POST":
        outcome = request.POST.get("outcome")
        if outcome not in (DemoPayment.Status.PAID, DemoPayment.Status.FAILED):
            return HttpResponseBadRequest("Choose a simulated payment outcome.")
        DemoPayment.objects.filter(pk=reference, status__in=simulator.OPEN).update(status=outcome)
        return redirect("order", order_id=order.pk)
    return render(request, "shop/demo_payment.html", {"payment": payment, "order": order})
