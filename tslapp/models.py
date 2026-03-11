import uuid
from django.db import models
from django.contrib.auth.models import (
    AbstractBaseUser,
    BaseUserManager,
    PermissionsMixin,
)
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from datetime import timedelta
from django.utils.text import slugify
import random
import string

# ─────────────────────────────────────────────────────────────
#  MANAGER
# ─────────────────────────────────────────────────────────────

class TSLUserManager(BaseUserManager):
    """
    Custom manager for TSLUser.
    Email is the unique identifier instead of username.
    """

    def _create_user(self, email, password, first_name, last_name, **extra_fields):
        if not email:
            raise ValueError(_("An email address is required."))
        if not first_name:
            raise ValueError(_("A first name is required."))
        if not last_name:
            raise ValueError(_("A last name is required."))

        email = self.normalize_email(email)
        user = self.model(
            email=email,
            first_name=first_name.strip().title(),
            last_name=last_name.strip().title(),
            **extra_fields,
        )
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, first_name="", last_name="", **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        extra_fields.setdefault("is_active", True)
        return self._create_user(email, password, first_name, last_name, **extra_fields)

    def create_superuser(self, email, password, first_name="Admin", last_name="User", **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        extra_fields.setdefault("is_verified", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError(_("Superuser must have is_staff=True."))
        if extra_fields.get("is_superuser") is not True:
            raise ValueError(_("Superuser must have is_superuser=True."))

        return self._create_user(email, password, first_name, last_name, **extra_fields)


# ─────────────────────────────────────────────────────────────
#  CUSTOM USER MODEL
# ─────────────────────────────────────────────────────────────

class TSLUser(AbstractBaseUser, PermissionsMixin):
    """
    Custom user model for TSL Brands.

    Fields captured from the registration form:
      - first_name
      - last_name
      - phone_prefix  (country calling code, e.g. "+44")
      - phone_number
      - email
      - password      (handled by AbstractBaseUser)

    Additional account management fields are included for a
    complete production-ready setup.
    """

    # ── Primary key ──────────────────────────────────────────
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        help_text=_("Unique identifier for this user (UUID4)."),
    )

    # ── Core registration fields ─────────────────────────────
    first_name = models.CharField(
        _("first name"),
        max_length=80,
    )
    last_name = models.CharField(
        _("last name"),
        max_length=80,
    )
    email = models.EmailField(
        _("email address"),
        unique=True,
        db_index=True,
        help_text=_("Used as the login credential. Must be unique."),
    )

    # ── Phone ────────────────────────────────────────────────
    phone_prefix = models.CharField(
        _("phone prefix"),
        max_length=8,
        blank=True,
        default="+1",
        help_text=_("Country calling code, e.g. +44, +1, +234."),
    )

    phone_number = models.CharField(
        _("phone number"),
        max_length=20,
        blank=True,
        help_text=_("Local number without the country code."),
    )


    # ── Address ────────────────────────────────────────────────
    address = models.TextField(
        _("address"),
        blank=True,
        help_text=_("Full residential or business address."),
    )


    # ── Avatar ───────────────────────────────────────────────────
    avatar = models.ImageField(
        _("avatar"),
        upload_to="avatars/",
        blank=True,
        null=True,
        help_text=_("Profile photo. JPEG, PNG or WebP, max 2 MB."),
    )

    
    # ── Account status ───────────────────────────────────────
    is_active = models.BooleanField(
        _("active"),
        default=True,
        help_text=_(
            "Designates whether this user account is active. "
            "Deactivate instead of deleting accounts."
        ),
    )
    is_staff = models.BooleanField(
        _("staff status"),
        default=False,
        help_text=_("Designates whether the user can log into the admin site."),
    )
    is_verified = models.BooleanField(
        _("email verified"),
        default=False,
        help_text=_("True once the user confirms their email address."),
    )

  

    # ── Marketing / Terms ────────────────────────────────────
    agreed_to_terms = models.BooleanField(
        _("agreed to terms"),
        default=False,
        help_text=_("User accepted the Terms & Conditions during sign-up."),
    )
    marketing_opt_in = models.BooleanField(
        _("marketing opt-in"),
        default=False,
        help_text=_("User agreed to receive promotional emails."),
    )

    # ── Timestamps ───────────────────────────────────────────
    date_joined = models.DateTimeField(
        _("date joined"),
        default=timezone.now,
    )
    last_login = models.DateTimeField(
        _("last login"),
        null=True,
        blank=True,
    )
    updated_at = models.DateTimeField(
        _("updated at"),
        auto_now=True,
    )

    # ── Manager ──────────────────────────────────────────────
    objects = TSLUserManager()

    # ── Auth config ──────────────────────────────────────────
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["first_name", "last_name"]  # prompted by createsuperuser

    class Meta:
        verbose_name = _("User")
        verbose_name_plural = _("Users")
        ordering = ["-date_joined"]
        indexes = [
            models.Index(fields=["email"]),
            models.Index(fields=["last_name", "first_name"]),
        ]

    # ── Dunder methods ───────────────────────────────────────
    def __str__(self):
        return f"{self.full_name} <{self.email}>"

    def __repr__(self):
        return (
            f"<TSLUser id={self.id} email={self.email!r} "
            f"is_active={self.is_active}>"
        )

    # ── Properties ───────────────────────────────────────────
    @property
    def full_name(self):
        """Return the user's full name, stripped of extra whitespace."""
        return f"{self.first_name} {self.last_name}".strip()

    @property
    def initials(self):
        """Return up to two-letter initials for avatar placeholders."""
        parts = self.full_name.split()
        return "".join(p[0].upper() for p in parts[:2])

    @property
    def full_phone(self):
        """Return the full international phone number."""
        if self.phone_number:
            return f"{self.phone_prefix}{self.phone_number}"
        return ""

    # ── Helper methods ───────────────────────────────────────
    def get_full_name(self):
        """Django convention — used by some built-in views."""
        return self.full_name

    def get_short_name(self):
        """Django convention."""
        return self.first_name




class ProductCategory(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=150, unique=True)
    slug = models.SlugField(unique=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Product(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    category = models.ForeignKey(
        ProductCategory,
        on_delete=models.PROTECT,
        related_name="products",
    )
    name = models.CharField(max_length=200)
    slug = models.SlugField(unique=True)
    description = models.TextField(blank=True)
    base_price = models.DecimalField(max_digits=10, decimal_places=2)
    sale_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    image = models.ImageField(upload_to='products/', null=True, blank=True)         # main product image
    tags = models.JSONField(blank=True, default=list)
    is_active = models.BooleanField(default=True)
    is_featured = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class ProductVariant(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="variants")
    size = models.CharField(max_length=50, blank=True)
    color = models.CharField(max_length=50, blank=True)
    image = models.ImageField(upload_to='variants/', null=True, blank=True)         # per-variant image (e.g. colour swatch)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    sku = models.CharField(max_length=100, blank=True, unique=True)
    stock = models.PositiveIntegerField(default=999)

    class Meta:
        unique_together = [['product', 'size', 'color']]
        ordering = ['size', 'color']

    def __str__(self):
        parts = [self.product.name]
        if self.size:  parts.append(self.size)
        if self.color: parts.append(self.color)
        return " – ".join(parts)

    def save(self, *args, **kwargs):
        if not self.price:
            self.price = self.product.base_price
        if not self.sku:
            self.sku = f"{slugify(self.product.name)[:20]}-{self.size or 'NA'}-{self.color or 'NA'}".upper()
        super().save(*args, **kwargs)


class Cart(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey("tslapp.TSLUser", on_delete=models.CASCADE, related_name="carts")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Cart ({self.user.email})"



class CartItem(models.Model):
    DESIGN_CHOICES = [
        ('upload', 'Upload My Design'),
        ('hire',   'Hire a Designer'),
    ]

    id             = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    cart           = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items")
    variant        = models.ForeignKey(ProductVariant, on_delete=models.PROTECT)
    quantity       = models.PositiveIntegerField(default=1)
    price_at_time  = models.DecimalField(max_digits=10, decimal_places=2)
    design_option  = models.CharField(
        max_length=10, choices=DESIGN_CHOICES, default='upload'
    )

    def __str__(self):
        return f"{self.variant} × {self.quantity}"
    

class CartUpload(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    cart_item = models.ForeignKey(CartItem, on_delete=models.CASCADE, related_name="uploads")
    file = models.FileField(upload_to="cart_uploads/")
    note = models.CharField(max_length=255, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Upload for {self.cart_item.variant}"



class Order(models.Model):
    STATUS_CHOICES = [
        ("pending",         "Pending"),
        ("paid",            "Paid"),            # ← NEW: Paystack payment confirmed
        ("payment_failed",  "Payment Failed"),  # ← NEW: Paystack payment failed
        ("processing",      "Processing"),
        ("printing",        "Printing"),
        ("completed",       "Completed"),
        ("cancelled",       "Cancelled"),
    ]

    PAYMENT_CHOICES = [
        ("paystack", "Card / USSD / Mobile Money"),  # ← NEW
        ("bank",     "Bank Transfer (Paystack)"),     # ← NEW (replaces old manual bank)
        ("cod",      "Pay on Delivery"),
    ]

    id             = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user           = models.ForeignKey("tslapp.TSLUser", on_delete=models.PROTECT)
    cart           = models.OneToOneField(Cart, on_delete=models.PROTECT)
    status         = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    total_amount   = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    created_at     = models.DateTimeField(auto_now_add=True)

    # ── Billing details ──────────────────────────────────────────
    first_name     = models.CharField(max_length=80,  blank=True, default="")
    last_name      = models.CharField(max_length=80,  blank=True, default="")
    company        = models.CharField(max_length=120, blank=True, default="")
    email          = models.EmailField(blank=True,    default="")
    phone          = models.CharField(max_length=20,  blank=True, default="")
    state          = models.CharField(max_length=60,  blank=True, default="")
    city           = models.CharField(max_length=100, blank=True, default="")
    address        = models.CharField(max_length=255, blank=True, default="")
    address2       = models.CharField(max_length=255, blank=True, default="")
    order_notes    = models.TextField(blank=True,     default="")

    # ── Payment ──────────────────────────────────────────────────
    payment_method = models.CharField(max_length=20, choices=PAYMENT_CHOICES, blank=True, default="")

    # ── Paystack fields (NEW) ─────────────────────────────────────
    paystack_ref     = models.CharField(max_length=100, blank=True, default="", db_index=True)
    paystack_paid_at = models.CharField(max_length=50,  blank=True, default="")
    paystack_channel = models.CharField(max_length=30,  blank=True, default="")

    # ── Optional separate shipping address ───────────────────────
    ship_different = models.BooleanField(default=False)
    ship_state     = models.CharField(max_length=60,  blank=True, default="")
    ship_city      = models.CharField(max_length=100, blank=True, default="")
    ship_address   = models.CharField(max_length=255, blank=True, default="")
    ship_address2  = models.CharField(max_length=255, blank=True, default="")

    def __str__(self):
        return f"Order {self.id}"

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}".strip()

    @property
    def shipping_state(self):
        return self.ship_state if self.ship_different else self.state

    @property
    def shipping_city(self):
        return self.ship_city if self.ship_different else self.city

    @property
    def shipping_address(self):
        return self.ship_address if self.ship_different else self.address



class OrderItem(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product_name = models.CharField(max_length=200)
    variant_size = models.CharField(max_length=50, blank=True)
    variant_color = models.CharField(max_length=50, blank=True)
    quantity = models.PositiveIntegerField()
    price = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        return self.product_name



# ─────────────────────────────────────────────────────────────
#  MANAGER
# ─────────────────────────────────────────────────────────────

class PasswordResetCodeManager(models.Manager):

    def create_code(self, user):
        """
        Invalidate any previous codes for this user, then create a
        fresh 6-digit code that expires in 15 minutes.
        """
        self.filter(user=user).update(is_used=True)   # invalidate old codes

        code = ''.join(random.choices(string.digits, k=6))
        token = uuid.uuid4().hex                       # one-time token returned after verify

        return self.create(
            user=user,
            code=code,
            token=token,
            expires_at=timezone.now() + timedelta(minutes=15),
        )

    def get_valid(self, user, code):
        """
        Return the PasswordResetCode if the code is valid, unused, and
        not expired. Returns None otherwise.
        """
        try:
            return self.get(
                user=user,
                code=code,
                is_used=False,
                expires_at__gt=timezone.now(),
            )
        except self.model.DoesNotExist:
            return None

    def get_valid_by_token(self, user, token):
        """
        Return the PasswordResetCode for a verified token that hasn't
        been used for the final password reset yet.
        """
        try:
            return self.get(
                user=user,
                token=token,
                is_used=False,
                is_verified=True,
                expires_at__gt=timezone.now(),
            )
        except self.model.DoesNotExist:
            return None


# ─────────────────────────────────────────────────────────────
#  MODEL
# ─────────────────────────────────────────────────────────────

class PasswordResetCode(models.Model):
    """
    Stores a 6-digit OTP code for password reset.

    Flow:
      1. ``create_code()``     → generates code + token, emails code to user
      2. ``get_valid()``       → verifies the 6-digit code; marks is_verified=True
      3. ``get_valid_by_token()`` → used when the user submits the new password;
                                    marks is_used=True to prevent reuse
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    user = models.ForeignKey(
        TSLUser,
        on_delete=models.CASCADE,
        related_name="password_reset_codes",
        verbose_name=_("user"),
    )

    # The 6-digit numeric code sent to the user's email
    code = models.CharField(
        _("reset code"),
        max_length=6,
    )

    # Opaque token returned to the browser after successful OTP verification.
    # Used as a second factor when submitting the new password so the code
    # cannot be bypassed by guessing only the email.
    token = models.CharField(
        _("reset token"),
        max_length=64,
        unique=True,
    )

    # Lifecycle flags
    is_verified = models.BooleanField(
        _("OTP verified"),
        default=False,
        help_text=_("True once the user correctly enters the 6-digit code."),
    )
    is_used = models.BooleanField(
        _("used"),
        default=False,
        help_text=_("True once the password has been successfully reset (or invalidated)."),
    )

    # Timestamps
    expires_at = models.DateTimeField(_("expires at"))
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)

    # Audit — record which IP requested the reset (optional but useful)
    request_ip = models.GenericIPAddressField(
        _("request IP"),
        null=True,
        blank=True,
    )

    objects = PasswordResetCodeManager()

    class Meta:
        verbose_name = _("Password Reset Code")
        verbose_name_plural = _("Password Reset Codes")
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "is_used"]),
            models.Index(fields=["token"]),
        ]

    def __str__(self):
        return f"ResetCode for {self.user.email} ({'used' if self.is_used else 'active'})"

    # ── Helpers ──────────────────────────────────────────────

    @property
    def is_expired(self):
        return timezone.now() > self.expires_at

    @property
    def is_valid(self):
        return not self.is_used and not self.is_expired

    def mark_verified(self):
        """Call after the user enters the correct 6-digit code."""
        self.is_verified = True
        self.save(update_fields=["is_verified"])

    def mark_used(self):
        """Call after the password has been successfully updated."""
        self.is_used = True
        self.save(update_fields=["is_used"])