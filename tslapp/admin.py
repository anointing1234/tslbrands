# tslapp/admin.py
from django.contrib import admin
from django.contrib import messages
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from django.urls import path, reverse
from django.http import HttpResponseRedirect
from unfold.admin import ModelAdmin, TabularInline
from unfold.decorators import display
from unfold.contrib.filters.admin import (
    RangeDateFilter,
    ChoicesDropdownFilter,
    RelatedDropdownFilter,
)

from .models import (
    TSLUser,
    ProductCategory,
    Product,
    ProductVariant,
    Cart,
    CartItem,
    CartUpload,
    Order,
    OrderItem,
    PasswordResetCode,
)

# ─────────────────────────────────────────────────────────────
#  BRAND PALETTE  (mirrors UNFOLD primary green)
# ─────────────────────────────────────────────────────────────
#  primary-500  = rgb(0,128,0)     → main action green
#  primary-600  = rgb(0,110,0)     → darker green
#  primary-100  = rgb(210,240,210) → light green tint
#  Status colours stay distinct so they still read clearly.

# Each tuple: (text-color, background-color, border-color)
ORDER_STATUS_STYLES = {
    "pending":    ("#92400e", "#fffbeb", "#f59e0b"),   # amber
    "processing": ("#006e00", "#d2f0d2", "#007800"),   # brand green
    "printing":   ("#3730a3", "#eef2ff", "#6366f1"),   # indigo
    "completed":  ("#004400", "#d2f0d2", "#007800"),   # deep green
    "cancelled":  ("#991b1b", "#fef2f2", "#ef4444"),   # red
}

ORDER_STATUS_ICONS = {
    "pending":    "⏳",
    "processing": "⚙️",
    "printing":   "🖨️",
    "completed":  "✅",
    "cancelled":  "❌",
}

ORDER_STATUS_CHOICES = [
    ("pending",    "Pending"),
    ("processing", "Processing"),
    ("printing",   "Printing"),
    ("completed",  "Completed"),
    ("cancelled",  "Cancelled"),
]

NEXT_STATUS = {
    "pending":    "processing",
    "processing": "printing",
    "printing":   "completed",
}


def _naira(value):
    """Format a numeric value as ₦1,234,567.89"""
    try:
        return f"₦{float(value):,.2f}"
    except (TypeError, ValueError):
        return f"₦{value}"


def _status_badge(status, large=False):
    """Coloured pill badge consistent with the brand green palette."""
    text, bg, border = ORDER_STATUS_STYLES.get(status, ("#374151", "#f3f4f6", "#9ca3af"))
    icon  = ORDER_STATUS_ICONS.get(status, "")
    size  = "13px" if large else "11px"
    pad   = "5px 13px" if large else "3px 9px"
    return format_html(
        '<span style="display:inline-flex;align-items:center;gap:5px;'
        '             padding:{pad};border-radius:999px;font-size:{size};font-weight:600;'
        '             background:{bg};color:{text};border:1.5px solid {border};">'
        '{icon}&nbsp;{label}'
        '</span>',
        pad=pad, size=size, bg=bg, text=text, border=border,
        icon=icon, label=status.title(),
    )


# ─────────────────────────────────────────────────────────────
#  BULK ACTIONS
# ─────────────────────────────────────────────────────────────

def _make_bulk_status_action(new_status):
    icon  = ORDER_STATUS_ICONS.get(new_status, "")
    label = f"Mark as {icon} {new_status.title()}"

    def action(modeladmin, request, queryset):
        updated = queryset.exclude(status=new_status).update(status=new_status)
        modeladmin.message_user(
            request,
            f"{updated} order(s) marked as '{new_status.title()}'.",
            messages.SUCCESS,
        )

    action.__name__           = f"mark_{new_status}"
    action.short_description  = label
    return action


mark_pending    = _make_bulk_status_action("pending")
mark_processing = _make_bulk_status_action("processing")
mark_printing   = _make_bulk_status_action("printing")
mark_completed  = _make_bulk_status_action("completed")
mark_cancelled  = _make_bulk_status_action("cancelled")


# ─────────────────────────────────────────────────────────────
#  USERS
# ─────────────────────────────────────────────────────────────

@admin.register(TSLUser)
class TSLUserAdmin(ModelAdmin):
    list_display = [
        "avatar_thumb", "email", "full_name_display",
        "phone_display", "is_active", "is_verified", "date_joined",
    ]
    list_filter        = ["is_active", "is_staff", "is_verified", "marketing_opt_in"]
    search_fields      = ["email", "first_name", "last_name", "phone_number"]
    ordering           = ["-date_joined"]
    list_display_links = ["email"]
    list_per_page      = 25

    fieldsets = (
        ("Personal Information", {
            "fields": (
                ("first_name", "last_name"),
                "email",
                ("phone_prefix", "phone_number"),
                "address",
                "avatar",
            ),
        }),
        ("Account Status", {
            "fields": (
                ("is_active", "is_staff", "is_verified"),
                ("agreed_to_terms", "marketing_opt_in"),
            ),
        }),
        ("Timestamps", {
            "fields": ("date_joined", "last_login", "updated_at"),
            "classes": ("collapse",),
        }),
    )
    readonly_fields = ["date_joined", "last_login", "updated_at", "initials"]

    @display(description="")
    def avatar_thumb(self, obj):
        if getattr(obj, "avatar", None) and obj.avatar:
            return format_html(
                '<img src="{}" style="height:36px;width:36px;border-radius:50%;object-fit:cover;" />',
                obj.avatar.url,
            )
        initials = (
            obj.first_name[:1].upper() + obj.last_name[:1].upper()
            if obj.first_name else obj.email[:2].upper()
        )
        # Avatar fallback uses brand green
        return format_html(
            '<div style="height:36px;width:36px;border-radius:50%;'
            '            background:#007800;color:#fff;display:flex;'
            '            align-items:center;justify-content:center;'
            '            font-weight:700;font-size:13px;">{}</div>',
            initials,
        )

    @display(description="Full Name")
    def full_name_display(self, obj):
        return obj.full_name or "—"

    @display(description="Phone")
    def phone_display(self, obj):
        if obj.phone_number:
            return f"{obj.phone_prefix or ''} {obj.phone_number}".strip()
        return "—"


# ─────────────────────────────────────────────────────────────
#  PRODUCTS
# ─────────────────────────────────────────────────────────────

@admin.register(ProductCategory)
class ProductCategoryAdmin(ModelAdmin):
    list_display        = ["name", "slug", "is_active", "created_at"]
    list_filter         = ["is_active"]
    search_fields       = ["name", "description"]
    prepopulated_fields = {"slug": ("name",)}
    ordering            = ["name"]


@admin.register(ProductVariant)
class ProductVariantAdmin(ModelAdmin):
    list_display  = ["variant_image_preview", "product", "size", "color", "price_display", "sku", "stock_badge"]
    list_filter   = [("product", RelatedDropdownFilter)]
    search_fields = ["product__name", "sku", "size", "color"]
    ordering      = ["product", "size", "color"]

    @display(description="Image")
    def variant_image_preview(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" style="height:48px;width:48px;object-fit:cover;border-radius:6px;" />',
                obj.image.url,
            )
        return "—"

    @display(description="Price")
    def price_display(self, obj):
        return format_html('<span style="font-weight:600;color:#004400;">{}</span>', _naira(obj.price))

    @display(description="Stock")
    def stock_badge(self, obj):
        if obj.stock == 0:
            return format_html(
                '<span style="background:#fef2f2;color:#991b1b;border:1px solid #ef4444;'
                '             padding:2px 8px;border-radius:999px;font-size:11px;font-weight:600;">'
                'Out of stock</span>'
            )
        if obj.stock < 5:
            return format_html(
                '<span style="background:#fffbeb;color:#92400e;border:1px solid #f59e0b;'
                '             padding:2px 8px;border-radius:999px;font-size:11px;font-weight:600;">'
                'Low — {}</span>',
                obj.stock,
            )
        return format_html(
            '<span style="background:#d2f0d2;color:#004400;border:1px solid #007800;'
            '             padding:2px 8px;border-radius:999px;font-size:11px;font-weight:600;">'
            '{}</span>',
            obj.stock,
        )


class ProductVariantInline(TabularInline):
    model           = ProductVariant
    fields          = ["size", "color", "image", "variant_image_preview", "price", "sku", "stock"]
    readonly_fields = ["variant_image_preview"]
    extra           = 1
    show_change_link = True

    @display(description="Preview")
    def variant_image_preview(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" style="height:48px;width:48px;object-fit:cover;border-radius:6px;" />',
                obj.image.url,
            )
        return "—"


@admin.register(Product)
class ProductAdmin(ModelAdmin):
    list_display        = ["product_image_preview", "name", "category", "base_price_display", "sale_price_display", "is_active", "is_featured"]
    list_filter         = ["is_active", "is_featured", ("category", RelatedDropdownFilter)]
    search_fields       = ["name", "description", "slug"]
    prepopulated_fields = {"slug": ("name",)}
    inlines             = [ProductVariantInline]
    readonly_fields     = ["product_image_preview"]
    list_display_links  = ["product_image_preview", "name"]

    @display(description="Image")
    def product_image_preview(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" style="height:56px;width:56px;object-fit:cover;border-radius:8px;" />',
                obj.image.url,
            )
        return "—"

    @display(description="Base Price")
    def base_price_display(self, obj):
        return format_html('<span style="font-weight:600;color:#004400;">{}</span>', _naira(obj.base_price))

    @display(description="Sale Price")
    def sale_price_display(self, obj):
        if obj.sale_price:
            return format_html('<span style="font-weight:600;color:#991b1b;">{}</span>', _naira(obj.sale_price))
        return "—"

    fieldsets = (
        (None, {
            "fields": (("name", "slug"), "category", "description"),
        }),
        ("Media", {
            "fields": ("image", "product_image_preview"),
        }),
        ("Pricing", {
            "fields": (("base_price", "sale_price"),),
        }),
        ("Status & Visibility", {
            "fields": (("is_active", "is_featured"), "tags"),
        }),
    )


# ─────────────────────────────────────────────────────────────
#  CART
# ─────────────────────────────────────────────────────────────

class CartUploadInline(TabularInline):
    model           = CartUpload
    fields          = ["file", "note", "uploaded_at"]
    readonly_fields = ["uploaded_at"]
    extra           = 0
    max_num         = 8


@admin.register(Cart)
class CartAdmin(ModelAdmin):
    list_display    = ["user", "item_count", "is_active", "created_at"]
    list_filter     = ["is_active", "created_at"]
    search_fields   = ["user__email"]
    readonly_fields = ["created_at"]

    @display(description="Items")
    def item_count(self, obj):
        return obj.items.count()


@admin.register(CartItem)
class CartItemAdmin(ModelAdmin):
    list_display  = ["variant", "design_option", "quantity", "price_at_time_display", "cart_user", "upload_count", "cart_created"]
    list_filter   = ["design_option", "cart__is_active"]
    search_fields = ["variant__product__name", "variant__sku", "cart__user__email"]
    inlines       = [CartUploadInline]

    @display(description="Price")
    def price_at_time_display(self, obj):
        return format_html('<span style="font-weight:600;color:#004400;">{}</span>', _naira(obj.price_at_time))

    @display(description="User")
    def cart_user(self, obj):
        return obj.cart.user.email if obj.cart and obj.cart.user else "—"

    @display(description="Cart Created")
    def cart_created(self, obj):
        return obj.cart.created_at if obj.cart else "—"

    @display(description="Uploads")
    def upload_count(self, obj):
        count = obj.uploads.count()
        return count if count else "—"


@admin.register(CartUpload)
class CartUploadAdmin(ModelAdmin):
    list_display    = ["cart_item", "cart_user", "design_option", "file_link", "note", "uploaded_at"]
    list_filter     = ["uploaded_at"]
    search_fields   = ["cart_item__variant__product__name", "cart_item__cart__user__email", "note"]
    readonly_fields = ["uploaded_at", "file_link"]
    ordering        = ["-uploaded_at"]

    @display(description="User")
    def cart_user(self, obj):
        try:
            return obj.cart_item.cart.user.email
        except Exception:
            return "—"

    @display(description="Design Option")
    def design_option(self, obj):
        try:
            return obj.cart_item.get_design_option_display()
        except Exception:
            return "—"

    @display(description="File")
    def file_link(self, obj):
        if obj.file:
            return format_html(
                '<a href="{}" target="_blank" style="color:#007800;font-weight:500;">📎 {}</a>',
                obj.file.url,
                obj.file.name.split("/")[-1],
            )
        return "—"


# ─────────────────────────────────────────────────────────────
#  ORDERS
# ─────────────────────────────────────────────────────────────

class OrderItemInline(TabularInline):
    model           = OrderItem
    fields          = ["product_name", "variant_size", "variant_color", "quantity", "price"]
    readonly_fields = ["product_name", "variant_size", "variant_color", "quantity", "price"]
    extra           = 0
    can_delete      = False
    verbose_name        = "Item"
    verbose_name_plural = "Order Items"


@admin.register(Order)
class OrderAdmin(ModelAdmin):
    # ── List ───────────────────────────────────────────────────
    list_display = [
        "order_id_display",
        "customer_display",
        "status_badge",
        "total_display",
        "item_count",
        "created_at",
        "quick_actions",
    ]
    list_filter   = [
        ("status", ChoicesDropdownFilter),
        ("created_at", RangeDateFilter),
    ]
    search_fields  = ["user__email", "user__first_name", "user__last_name", "id"]
    date_hierarchy = "created_at"
    ordering       = ["-created_at"]
    list_per_page  = 20
    actions        = [mark_pending, mark_processing, mark_printing, mark_completed, mark_cancelled]

    # ── Detail ─────────────────────────────────────────────────
    readonly_fields = [
        "id", "created_at", "cart", "total_amount",
        "status_badge_large", "order_timeline",
    ]
    inlines = [OrderItemInline]

    fieldsets = (
        ("Order Summary", {
            "fields": (
                ("id", "created_at"),
                "user",
                ("total_amount", "status_badge_large"),
            ),
        }),
        ("Update Status", {
            "description": (
                "Change the dropdown below and Save, or use the Quick Action "
                "buttons on the order list to advance status in a single click."
            ),
            "fields": ("status",),
        }),
        ("Fulfilment Timeline", {
            "fields": ("order_timeline",),
        }),
        ("Linked Cart", {
            "fields": ("cart",),
            "classes": ("collapse",),
        }),
    )

    # ── Custom URL: single-click status change ─────────────────
    def get_urls(self):
        urls = super().get_urls()
        custom = [
            path(
                "<pk>/set-status/<new_status>/",
                self.admin_site.admin_view(self.set_status_view),
                name="tslapp_order_set_status",
            ),
        ]
        return custom + urls

    def set_status_view(self, request, pk, new_status):
        valid = [s for s, _ in ORDER_STATUS_CHOICES]
        if new_status not in valid:
            self.message_user(request, "Invalid status.", messages.ERROR)
        else:
            try:
                order        = Order.objects.get(pk=pk)
                old          = order.status
                order.status = new_status
                order.save(update_fields=["status"])
                self.message_user(
                    request,
                    f"Order #{str(pk)[:8].upper()} updated: {old.title()} → {new_status.title()}",
                    messages.SUCCESS,
                )
            except Order.DoesNotExist:
                self.message_user(request, "Order not found.", messages.ERROR)

        return HttpResponseRedirect(reverse("admin:tslapp_order_changelist"))

    # ── Display helpers ────────────────────────────────────────

    @display(description="Order ID")
    def order_id_display(self, obj):
        url   = reverse("admin:tslapp_order_change", args=[obj.pk])
        short = str(obj.id)[:8].upper()
        return format_html(
            '<a href="{}" style="font-family:monospace;font-weight:700;'
            '   color:#007800;letter-spacing:0.5px;">#{}</a>',
            url, short,
        )

    @display(description="Customer")
    def customer_display(self, obj):
        if obj.user:
            name = obj.user.get_full_name() or obj.user.email
            return format_html(
                '<div style="line-height:1.4;">'
                '<strong style="font-size:13px;color:#111827;">{}</strong><br>'
                '<span style="color:#6b7280;font-size:11px;">{}</span>'
                '</div>',
                name, obj.user.email,
            )
        return "—"

    @display(description="Status")
    def status_badge(self, obj):
        return _status_badge(obj.status)

    @display(description="Status")
    def status_badge_large(self, obj):
        return _status_badge(obj.status, large=True)

    @display(description="Total")
    def total_display(self, obj):
        return format_html(
            '<strong style="font-size:14px;color:#004400;">{}</strong>',
            _naira(obj.total_amount),
        )

    @display(description="Items")
    def item_count(self, obj):
        n = obj.items.count()
        return format_html(
            '<span style="background:#d2f0d2;color:#004400;border:1px solid #007800;'
            '             padding:2px 8px;border-radius:999px;font-size:11px;">'
            '{}&nbsp;item{}</span>',
            n, "s" if n != 1 else "",
        )

    @display(description="Quick Actions")
    def quick_actions(self, obj):
        """
        Inline action buttons in the list row.
        Advance button — matches the next status colour (green for processing/completed).
        Cancel button  — red, shown only while order is still active.
        """
        buttons = []

        # Advance ──────────────────────────────────────────────
        nxt = NEXT_STATUS.get(obj.status)
        if nxt:
            text, bg, border = ORDER_STATUS_STYLES[nxt]
            icon = ORDER_STATUS_ICONS[nxt]
            url  = reverse("admin:tslapp_order_set_status", args=[obj.pk, nxt])
            buttons.append(format_html(
                '<a href="{url}"'
                '   onclick="return confirm(\'Move order #{id} to {label}?\');"'
                '   style="display:inline-flex;align-items:center;gap:4px;'
                '          padding:4px 11px;border-radius:6px;font-size:12px;font-weight:600;'
                '          background:{bg};color:{text};border:1.5px solid {border};'
                '          text-decoration:none;margin-right:5px;white-space:nowrap;">'
                '{icon}&nbsp;{label}'
                '</a>',
                url=url, id=str(obj.pk)[:8].upper(),
                label=nxt.title(), icon=icon,
                bg=bg, text=text, border=border,
            ))

        # Cancel ───────────────────────────────────────────────
        if obj.status not in ("cancelled", "completed"):
            cancel_url = reverse("admin:tslapp_order_set_status", args=[obj.pk, "cancelled"])
            buttons.append(format_html(
                '<a href="{url}"'
                '   onclick="return confirm(\'Cancel order #{id}? This cannot be undone.\');"'
                '   style="display:inline-flex;align-items:center;gap:4px;'
                '          padding:4px 11px;border-radius:6px;font-size:12px;font-weight:600;'
                '          background:#fef2f2;color:#991b1b;border:1.5px solid #ef4444;'
                '          text-decoration:none;white-space:nowrap;">'
                '❌&nbsp;Cancel'
                '</a>',
                url=cancel_url, id=str(obj.pk)[:8].upper(),
            ))

        return mark_safe("".join(str(b) for b in buttons)) if buttons else "—"

    @display(description="Fulfilment Timeline")
    def order_timeline(self, obj):
        """
        Horizontal step-tracker using the brand green palette.
        Completed steps  → solid green circle ✓
        Current step     → green-bordered ring with status icon
        Future steps     → grey ring
        Connector lines  → brand green when passed, light grey when not
        """
        steps = ["pending", "processing", "printing", "completed"]

        if obj.status == "cancelled":
            return format_html(
                '<div style="display:inline-flex;align-items:center;gap:10px;'
                '            padding:14px 18px;border-radius:10px;'
                '            background:#fef2f2;border:1.5px solid #ef4444;">'
                '  <span style="font-size:22px;">❌</span>'
                '  <span style="color:#991b1b;font-weight:700;font-size:14px;">Order Cancelled</span>'
                '</div>'
            )

        current_idx = steps.index(obj.status) if obj.status in steps else -1
        parts = []

        for i, step in enumerate(steps):
            text, bg, border = ORDER_STATUS_STYLES[step]
            icon = ORDER_STATUS_ICONS[step]

            if i < current_idx:
                # passed — solid brand green with white tick
                circle = format_html(
                    '<div style="width:38px;height:38px;border-radius:50%;flex-shrink:0;'
                    '            background:#007800;color:#fff;'
                    '            display:flex;align-items:center;justify-content:center;'
                    '            font-size:18px;font-weight:700;">✓</div>',
                )
                lbl_style = "color:#004400;font-weight:700;"
            elif i == current_idx:
                # active — tinted background, green border
                circle = format_html(
                    '<div style="width:38px;height:38px;border-radius:50%;flex-shrink:0;'
                    '            background:{bg};border:3px solid {border};color:{text};'
                    '            display:flex;align-items:center;justify-content:center;'
                    '            font-size:17px;">'
                    '{icon}</div>',
                    bg=bg, border=border, text=text, icon=icon,
                )
                lbl_style = f"color:{border};font-weight:700;"
            else:
                # future — muted grey
                circle = format_html(
                    '<div style="width:38px;height:38px;border-radius:50%;flex-shrink:0;'
                    '            background:#f9fafb;border:2px solid #d1d5db;color:#d1d5db;'
                    '            display:flex;align-items:center;justify-content:center;'
                    '            font-size:17px;">{icon}</div>',
                    icon=icon,
                )
                lbl_style = "color:#d1d5db;"

            parts.append(format_html(
                '<div style="display:flex;flex-direction:column;align-items:center;gap:6px;">'
                '  {circle}'
                '  <span style="font-size:10px;text-transform:uppercase;'
                '               letter-spacing:.5px;{lbl_style}">{label}</span>'
                '</div>',
                circle=circle, lbl_style=lbl_style, label=step.title(),
            ))

            if i < len(steps) - 1:
                line_color = "#007800" if i < current_idx else "#e5e7eb"
                parts.append(format_html(
                    '<div style="flex:1;height:3px;background:{};border-radius:2px;'
                    '            margin-bottom:20px;min-width:32px;"></div>',
                    line_color,
                ))

        return format_html(
            '<div style="display:flex;align-items:center;gap:6px;padding:18px 10px;">{}</div>',
            mark_safe("".join(str(p) for p in parts)),
        )


@admin.register(OrderItem)
class OrderItemAdmin(ModelAdmin):
    list_display  = ["product_name", "variant_info", "quantity", "price_display", "order_link", "status_badge"]
    search_fields = ["product_name", "order__id", "order__user__email"]
    list_filter   = [("order__status", ChoicesDropdownFilter)]
    list_per_page = 30

    @display(description="Variant")
    def variant_info(self, obj):
        parts = [p for p in [obj.variant_size, obj.variant_color] if p]
        return " / ".join(parts) or "—"

    @display(description="Price")
    def price_display(self, obj):
        return format_html('<span style="font-weight:600;color:#004400;">{}</span>', _naira(obj.price))

    @display(description="Order")
    def order_link(self, obj):
        url = reverse("admin:tslapp_order_change", args=[obj.order.pk])
        return format_html(
            '<a href="{}" style="font-family:monospace;font-weight:700;color:#007800;">#{}</a>',
            url, str(obj.order.pk)[:8].upper(),
        )

    @display(description="Status")
    def status_badge(self, obj):
        return _status_badge(obj.order.status)


# ─────────────────────────────────────────────────────────────
#  PASSWORD RESET
# ─────────────────────────────────────────────────────────────

@admin.register(PasswordResetCode)
class PasswordResetCodeAdmin(ModelAdmin):
    list_display    = [
        "user", "code", "is_verified", "is_used",
        "is_expired_display", "expires_at", "created_at", "request_ip",
    ]
    list_filter     = ["is_verified", "is_used", "created_at"]
    search_fields   = ["user__email", "code", "token"]
    readonly_fields = ["id", "code", "token", "created_at", "expires_at", "request_ip"]
    ordering        = ["-created_at"]

    def has_add_permission(self, request):
        return False

    @display(description="Expired")
    def is_expired_display(self, obj):
        if obj.is_expired:
            return format_html(
                '<span style="background:#fef2f2;color:#991b1b;border:1px solid #ef4444;'
                '             padding:2px 9px;border-radius:999px;font-size:11px;font-weight:600;">'
                'Expired</span>'
            )
        return format_html(
            '<span style="background:#d2f0d2;color:#004400;border:1px solid #007800;'
            '             padding:2px 9px;border-radius:999px;font-size:11px;font-weight:600;">'
            'Active</span>'
        )