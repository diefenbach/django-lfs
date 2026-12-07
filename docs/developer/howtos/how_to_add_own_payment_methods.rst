=====================================
How to add your own payment processor
=====================================

In this how-to you will learn how to add your own payment processor.

Create an application
=====================

First you need to create a default Django application (or use an existing one)
to put your plugin in. If you do not know how to do this, please
refer to the excellent `Django tutorial
<http://docs.djangoproject.com/en/dev/intro/tutorial01/>`_.

Implement the ``PaymentMethodProcessor`` class
==============================================

The main part of the plugin is a class that must provide a certain
API.

Create the class
----------------

Create a class that inherits from ``lfs.plugins.PaymentMethodProcessor``:

.. code-block:: python

    from lfs.plugins import PaymentMethodProcessor

    class MyPaymentMethodProcessor(PaymentMethodProcessor):
        pass


Add the ``process`` method
--------------------------

.. code-block:: python

    def process(self):
        total = self.order.price
        return {
            "accepted": True,
            "next_url": "http://www.acme.com/payment?id=4711&total=%s" % total,
        }

LFS calls this method when the customer submits the checkout page with this
payment method selected. In this method you can do whatever is necessary to
process your payment, e.g.:

* Call an API via HTTP(S)

* Redirect to another URL

Return Value
^^^^^^^^^^^^

The ``process`` method must return a dictionary with the following keys (most
of them are optional):

accepted (mandatory)
    Indicates whether the payment has been accepted. If this is
    ``False``, the customer stays on the checkout page and sees the
    ``message`` below. If this is ``True``, the customer is redirected to
    next_url or to the thank-you page of LFS.

message (optional)
    This message is displayed on the checkout page when the order is
    not accepted.

message_location (optional)
    The location where the message is displayed.

next_url (optional)
    The URL the customer is redirected to after the payment has been
    processed. If this is not given, the customer is redirected to the
    default thank-you page.

order_state (optional)
    The state the order should be set to. Only PAID is possible. If it
    is not given, the order stays in SUBMITTED.


Add the ``get_create_order_time`` method
----------------------------------------

.. code-block:: python

    from lfs.plugins import PM_ORDER_IMMEDIATELY

    def get_create_order_time(self):
        return PM_ORDER_ACCEPTED

LFS calls this method to determine when the order is created. It must return
one of the following values:

PM_ORDER_IMMEDIATELY
    The order is created immediately before the payment is processed.

PM_ORDER_ACCEPTED
    The order is created when the payment has been processed and accepted.

Vouchers with a usage limit
^^^^^^^^^^^^^^^^^^^^^^^^^^^

LFS reserves a voucher with a usage limit for the cart for 30 minutes as soon
as the customer enters it, and again (for another 30 minutes) before it calls
``process``; meanwhile other customers cannot take its last use. When
``get_create_order_time`` returns ``PM_ORDER_ACCEPTED``, the customer pays before
the order exists, and the reservation makes sure that the order created after
the payment gets the voucher the customer paid with. If the voucher is used up
(the customer's reservation expired and another customer took the last use),
LFS does not call ``process`` and shows the check and pay page again with a
message.

``lfs.order.utils.add_order(request)``, called after the payment, counts a
reserved voucher even when the reservation has expired, so it never fails
because of the voucher.

When the customer cancels the payment at the provider, your module must not
release the reservation: the customer is back in the shop with the voucher
still entered. ``lfs.voucher.utils.release_voucher_reservation`` is only for
removing or changing the voucher, which LFS does itself.

If your module starts the payment in a view of its own instead of in
``process`` (e.g. creates a payment at the provider through an AJAX call), it
may call ``lfs.voucher.utils.reserve_voucher(request)`` before asking the
provider, to refresh the reservation. It returns ``False`` when the voucher is
used up; then do not start the payment and send the customer back to the check
and pay page, which shows the order without the voucher.

Add the ``get_pay_link`` method
--------------------------------

To give the customer a link to revisit the payment provider and pay their
order (if something went wrong), LFS calls the ``get_pay_link`` method of your
class (this is optional).

.. code-block:: python

    def get_pay_link(self):
        return "http://www.acme.com/payment?id=4711&total=%s" % total

The complete plugin
===================

Here are all the pieces put together into the complete plugin:

.. code-block:: python

    from lfs.plugins import PaymentMethodProcessor
    from lfs.plugins import PM_ORDER_IMMEDIATELY

    class ACMEPaymentMethodProcessor(PaymentMethodProcessor):
        """
        Implements the ACME payment processor.
        """
        def process(self):
            return {
                "accepted": True,
                "next_url": self.get_pay_link(),
            }

        def get_create_order_time(self):
            return PM_ORDER_IMMEDIATELY

        def get_pay_link(self):
            total = self.order.price
            return "http://www.acme.com/payment?id=4711&total=%s" % total

In this example the order is created immediately and the customer is redirected
to the ACME page to pay the order. After paying, the customer might be
redirected to the ``thank-you`` page of LFS, but this is completely up to ACME.
However, if something goes wrong during payment, the customer can always go back
to ACME to pay the order, because the order confirmation e-mail contains the
pay link.

Plug in your payment method
===========================

Now that the code is ready, you can plug in your payment method:

#. Add the class to the :ref:`LFS_PAYMENT_METHOD_PROCESSORS
   <settings_lfs_payment_method_processors>` setting.

#. If you are using models (which is completely up to you), add the application
   to ``INSTALLED_APPS`` and run ``python manage.py migrate``.

#. :doc:`Add a new payment method </user/howtos/how_to_payment_method>` and
   select your payment method in the ``module`` field.

#. Select the ``type`` of your payment method. The following types are available:

   * Plain - no further fields are displayed.

   * Bank - fields to enter a bank account are displayed.

   * Credit Card - fields to enter a credit card are displayed.

#. Save the payment method.

Further hints
=============

* Within the ``PaymentMethodProcessor``, the request, the current order or the
  current cart are available as instance variables::

    self.request
    self.cart (only when get_create_order_time returns PM_ORDER_ACCEPTED)
    self.order (only when get_create_order_time returns PM_ORDER_IMMEDIATELY)

* When an external payment processor redirects to LFS, the id of the current
  order is still in the session. This means you can redirect to your own view
  and set the order state to PAID, for instance::

        from django.urls import reverse
        from django.http import HttpResponseRedirect
        from lfs.order.models import Order
        from lfs.plugins import PAID

        def acme_callback_success_view(request):
            order = Order.objects.get(pk=request.session.get("order"))
            order.state = PAID
            order.save()

            return HTTPRedirectResponse(reverse("lfs_thank_you"))

* All fields of the checkout form are available in the ``process`` method
  through the request variable, e.g.::

     request.POST.get("invoice_firstname")

See also
========

* :ref:`PaymentMethodProcessor API <payment_method_proccessor>`
