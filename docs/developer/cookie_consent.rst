.. index:: Cookie consent

.. _cookie_consent:

==============
Cookie consent
==============

The cookie banner asks visitors whether the shop may use analytics and advertising cookies. It consists of a banner
and a settings dialog (``lfs.cookie_consent``, part of ``LFS_APPS``).

* The choice is stored in the cookie ``cookie-consent``.
* Scripts learn it from the browser event ``lfs:consent-changed``.
* The banner loads no tracking itself.

When the banner is shown
========================

A shop that only sets the cookies it needs (session, CSRF) needs no consent. So by default LFS shows no banner, no
dialog and no "Cookie settings" link. They appear when

* an installed app declares a provider that needs consent (see below), or
* the setting ``LFS_COOKIE_CONSENT`` is ``True``, for scripts of the shop's own (see :ref:`settings`).

The dialog offers the technically necessary cookies (always on) and the categories analytics and advertising.

* A category appears only when an installed app declares a provider for it. The dialog lists the providers' names
  under it.
* With ``LFS_COOKIE_CONSENT``, both categories appear.
* "Accept all" accepts exactly the offered categories. A category nothing declares stays declined.

The tag ``{% cookie_banner %}`` renders the offered categories after the banner as
``<script type="application/json" id="lcc-categories">``. The script reads them from there. So "Accept all" does not
depend on which switches the shop's banner or dialog template shows.

The cookie stores a decision for each category that was offered when the visitor chose.

* The shop may offer a category later, say when an add-on that declares an advertising provider is installed. Then
  the banner appears again for visitors who have no decision on it. The dialog shows their earlier decisions. These
  stay in force until the visitor chooses again.
* A visitor whose categories are unchanged is not asked again.
* A cookie stored by LFS 1.18.3 or older names a decision for both categories. So it counts as complete.
* A cookie the script cannot read is reported on the browser console, and the banner asks again.

The default theme includes all parts by itself: the banner, the dialog, their stylesheet and script, and the link
"Cookie settings" in the footer.

Declaring a consent need in an add-on
=====================================

An add-on that loads a provider that needs consent declares it on its ``AppConfig``. It adds one entry per provider
and category. ``category`` is ``"analytics"`` or ``"advertising"``. ``name`` is shown to the visitor:

.. code-block:: python

    from django.apps import AppConfig


    class LfsGtmConfig(AppConfig):
        name = "lfs_gtm"
        lfs_consent = [
            {"category": "analytics", "name": "Google Tag Manager"},
            {"category": "advertising", "name": "Google Ads"},
        ]

An entry without a name or with another category fails the system check ``lfs.cookie_consent.E001``.

Wiring a provider to the consent
================================

The banner's script fires ``lfs:consent-changed`` on ``document``:

* when the visitor saves a choice,
* on every page load when a choice is stored (on ``DOMContentLoaded``).

Before it fires, the script sets ``window.lfsConsent`` to the same values (read-only). ``window.lfsConsent`` is
``null`` while the visitor has not chosen. It is ``undefined`` before the script has run.

``event.detail`` and ``window.lfsConsent`` hold the stored choice:

=============== ======== ==========================================================
Field           Type     Meaning
=============== ======== ==========================================================
``necessary``   boolean  Always ``true``
``analytics``   boolean  Consent to analytics (``false`` without a decision)
``advertising`` boolean  Consent to advertising (``false`` without a decision)
``timestamp``   number   When the choice was made, in milliseconds (``Date.now()``)
=============== ======== ==========================================================

Some scripts may start after the page has loaded:

* ``async`` scripts,
* scripts injected by a tag manager,
* scripts loaded with htmx.

They miss the event of the page load. Such a script reads ``window.lfsConsent`` first and then listens for
changes. Both happen in the same step, so no change is lost:

.. code-block:: javascript

    function applyConsent(consent) {
      // switch the provider on or off
    }
    if (window.lfsConsent) {
      applyConsent(window.lfsConsent);
    }
    document.addEventListener("lfs:consent-changed", function (event) {
      applyConsent(event.detail);
    });

A script loaded after ``lfs_cookie_consent/lfs_cookie_consent.js``, with ``defer`` on both, listens before the first
event. It needs only the listener. Matomo, for example, starts tracking only with consent:

.. code-block:: html

    <script>
      var _paq = window._paq = window._paq || [];
      _paq.push(["requireConsent"]);
      _paq.push(["trackPageView"]);
      document.addEventListener("lfs:consent-changed", function (event) {
        _paq.push([event.detail.analytics ? "setConsentGiven" : "forgetConsentGiven"]);
      });
    </script>
    <script defer src="https://matomo.example.com/matomo.js"></script>

For such a script, set ``LFS_COOKIE_CONSENT = True`` or declare it in an app of the project.

Your own theme
==============

A theme with its own ``lfs/base.html`` includes the parts itself. The tags render nothing when nothing needs consent.
They render the banner and dialog only once per page:

.. code-block:: html+django

    {% load static lfs_cookie_consent_tags %}
    {% cookie_consent_needed as consent_needed %}
    <head>
        {% if consent_needed %}<link rel="stylesheet" href="{% static 'lfs_cookie_consent/lfs_cookie_consent.css' %}">{% endif %}
    </head>
    <body>
        {% cookie_banner %}
        {% cookie_modal %}
        ...
        {% if consent_needed %}
            <a href="#" onclick="window.showCookieSettings(); return false;">Cookie settings</a>
            <script defer src="{% static 'lfs_cookie_consent/lfs_cookie_consent.js' %}"></script>
        {% endif %}
    </body>

The templates ``lfs_cookie_consent/cookie_banner.html`` and ``lfs_cookie_consent/cookie_modal.html`` can be
overridden like any other. ``lfs_cookie_consent/cookie_categories.html`` holds the dialog's categories. Keep the ids of
the buttons and toggles (``lcc-*``). The script uses them.

The dialog works with the keyboard:

* When it opens, the focus moves to its first switch.
* Tab and Shift+Tab cycle through its controls.
* Escape closes it like "Cancel".
* Then the focus returns to the element that opened it: the banner's "Settings" button or the "Cookie settings" link.

Each switch is a ``<button type="button" role="switch" aria-checked="…">``, labelled by its category. The script keeps
``aria-checked`` and the class ``lcc-active`` in step. An overridden ``cookie_modal.html`` should include
``cookie_categories.html`` rather than write the switches itself. If it does write them, they must be such buttons.
