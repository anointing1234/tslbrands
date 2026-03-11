import logging
import json
import os
import uuid
import requests
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views import View
from django.http import JsonResponse
from django.views.decorators.csrf import ensure_csrf_cookie
from django.utils.decorators import method_decorator
from django.contrib import messages
from django.utils import timezone
from django.core.files.storage import default_storage
from django.core.files.base import ContentFile
from django.conf import settings
from .models import (
    TSLUser,Order,
    PasswordResetCode,Product, 
    ProductCategory, ProductVariant,
     Cart, CartItem,CartUpload,  OrderItem )
from django.core.mail import send_mail
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db.models import Q, Min, Max, Sum
from django.core.paginator import Paginator
from decimal import Decimal
logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────
#  HELPERS  ← these were missing, causing NameError everywhere
# ─────────────────────────────────────────────────────────────

def get_customer_id(user):
    """
    Generate a stable CU-prefixed customer ID from the user's PK.
    Works with both integer PKs and UUID PKs.
    """
    raw = str(user.pk).replace('-', '')
    return f'CU{raw[:6].upper()}'


def json_response(success, data=None, message='', status=200):
    """
    Standardised JSON response used by every AJAX view.
    """
    payload = {'success': success, 'message': message}
    if data:
        payload.update(data)
    return JsonResponse(payload, status=status)


# ─────────────────────────────────────────────────────────────
#  PUBLIC / HOME PAGES
# ─────────────────────────────────────────────────────────────

def home(request):
    return render(request, 'home/index.html')

def about_us(request):
    return render(request, 'home/about_us.html')



def products(request):
    # ── Base queryset ──────────────────────────────────────────────
    qs = Product.objects.filter(is_active=True).select_related('category').prefetch_related('variants')

    # ── Sidebar data ──────────────────────────────────────────────
    categories   = ProductCategory.objects.filter(is_active=True)
    all_variants = ProductVariant.objects.all()
    all_sizes    = sorted(set(v.size  for v in all_variants if v.size))
    all_colors   = sorted(set(v.color for v in all_variants if v.color))
    all_tags     = sorted(set(tag for p in Product.objects.filter(is_active=True) for tag in (p.tags or [])))

    price_range = Product.objects.filter(is_active=True).aggregate(
        min_price=Min('base_price'),
        max_price=Max('base_price'),
    )
    min_price = float(price_range['min_price'] or 0)
    max_price = float(price_range['max_price'] or 9999)

    # ── GET params ────────────────────────────────────────────────
    selected_categories = request.GET.getlist('category')
    selected_sizes      = request.GET.getlist('size')
    selected_colors     = request.GET.getlist('color')
    selected_tags       = request.GET.getlist('tag')
    search_query        = request.GET.get('search', '').strip()
    sort_by             = request.GET.get('sort', 'latest')
    price_min_raw       = request.GET.get('price_min', min_price)
    price_max_raw       = request.GET.get('price_max', max_price)

    try:
        price_min = float(price_min_raw)
        price_max = float(price_max_raw)
    except (ValueError, TypeError):
        price_min = min_price
        price_max = max_price

    # ── Filters ───────────────────────────────────────────────────
    if selected_categories:
        qs = qs.filter(category__slug__in=selected_categories)

    if search_query:
        qs = qs.filter(
            Q(name__icontains=search_query) |
            Q(description__icontains=search_query) |
            Q(category__name__icontains=search_query)
        )

    if selected_sizes:
        qs = qs.filter(variants__size__in=selected_sizes)

    if selected_colors:
        qs = qs.filter(variants__color__in=selected_colors)

    if selected_tags:
        # SQLite doesn't support JSONField __contains lookup.
        # Filter in Python instead: keep products that have ANY selected tag.
        matching_ids = [
            p.pk for p in qs
            if any(tag in (p.tags or []) for tag in selected_tags)
        ]
        qs = Product.objects.filter(pk__in=matching_ids).select_related('category').prefetch_related('variants')

    # Price filter
    qs = qs.filter(
        Q(sale_price__isnull=False, sale_price__gte=price_min, sale_price__lte=price_max) |
        Q(sale_price__isnull=True,  base_price__gte=price_min, base_price__lte=price_max)
    )

    # ── Sort ──────────────────────────────────────────────────────
    sort_map = {
        'latest':     '-created_at',
        'oldest':     'created_at',
        'price_asc':  'base_price',
        'price_desc': '-base_price',
        'name_asc':   'name',
        'name_desc':  '-name',
    }
    qs = qs.order_by(sort_map.get(sort_by, '-created_at')).distinct()

    # ── Pagination ────────────────────────────────────────────────
    paginator   = Paginator(qs, 12)
    page_number = request.GET.get('page', 1)
    page_obj    = paginator.get_page(page_number)
    total_count = paginator.count

    context = {
        'page_obj':            page_obj,
        'products':            page_obj.object_list,
        'total_count':         total_count,
        'categories':          categories,
        'all_sizes':           all_sizes,
        'all_colors':          all_colors,
        'all_tags':            all_tags,
        'min_price':           min_price,
        'max_price':           max_price,
        'selected_categories': selected_categories,
        'selected_sizes':      selected_sizes,
        'selected_colors':     selected_colors,
        'selected_tags':       selected_tags,
        'search_query':        search_query,
        'sort_by':             sort_by,
        'price_min':           price_min,
        'price_max':           price_max,
    }
    return render(request, 'home/products.html', context)





# ─────────────────────────────────────────────────────────────────
#  PRODUCT DETAIL
# ─────────────────────────────────────────────────────────────────
def product_detail(request, slug):
    product  = get_object_or_404(Product, slug=slug, is_active=True)
    variants = product.variants.all()
    sizes    = sorted(set(v.size  for v in variants if v.size))
    colors   = sorted(set(v.color for v in variants if v.color))

    # Build lookup map for JS: { size: { color: { id, price } } }
    variant_map = {}
    for v in variants:
        s = v.size  or '__any__'
        c = v.color or '__any__'
        variant_map.setdefault(s, {})[c] = {
            'id':    str(v.id),
            'price': str(v.price or product.base_price),
        }

    related_products = Product.objects.filter(
        is_active=True,
        category=product.category,
    ).exclude(pk=product.pk).order_by('-created_at')[:4]

    context = {
        'product':          product,
        'sizes':            sizes,
        'colors':           colors,
        'variant_map_json': json.dumps(variant_map),
        'related_products': related_products,
        'user_logged_in':   request.user.is_authenticated,
    }
    return render(request, 'home/product_detail.html', context)


def cart(request):
    try:
        active_cart = Cart.objects.get(user=request.user, is_active=True)
        cart_items  = active_cart.items.select_related(
            'variant__product__category', 'variant'
        ).order_by('id')
    except Cart.DoesNotExist:
        active_cart = None
        cart_items  = []

    subtotal = sum(item.price_at_time * item.quantity for item in cart_items)

    return render(request, 'home/cart.html', {
        'cart':       active_cart,
        'cart_items': cart_items,
        'subtotal':   subtotal,
    })



def contact_us(request):
    return render(request, 'home/contact_us.html')

def register(request):
    return render(request, 'auth/register.html')

def login_view(request):
    return render(request, 'auth/login.html')


# ─────────────────────────────────────────────────────────────
#  AUTH — REGISTER
# ─────────────────────────────────────────────────────────────

@method_decorator(ensure_csrf_cookie, name='dispatch')
class RegisterView(View):

    def get(self, request):
        if request.user.is_authenticated:
            return redirect('/dashboard/')
        return render(request, 'accounts/register.html')

    def post(self, request):
        first_name = request.POST.get('first_name', '').strip()
        last_name  = request.POST.get('last_name', '').strip()
        phone      = request.POST.get('phone', '').strip()
        email      = request.POST.get('email', '').strip().lower()
        password   = request.POST.get('password', '')

        errors = {}
        if not first_name or len(first_name) < 2:
            errors['first_name'] = 'First name must be at least 2 characters.'
        if not last_name or len(last_name) < 2:
            errors['last_name'] = 'Last name must be at least 2 characters.'
        if not phone or len(phone) < 7:
            errors['phone'] = 'Please enter a valid phone number.'
        if not email or '@' not in email:
            errors['email'] = 'Please enter a valid email address.'
        elif TSLUser.objects.filter(email=email).exists():
            errors['email'] = 'An account with this email already exists.'
        if not password:
            errors['password'] = 'Password is required.'
        elif len(password) < 8:
            errors['password'] = 'Password must be at least 8 characters.'

        if errors:
            return json_response(False, {'errors': errors}, status=400)

        try:
            user = TSLUser.objects.create_user(
                email      = email,
                password   = password,
                first_name = first_name.title(),
                last_name  = last_name.title(),
            )
            user.phone_number    = phone
            user.agreed_to_terms = True
            user.save(update_fields=['phone_number', 'agreed_to_terms'])

            login(request, user)

            return json_response(
                True,
                {'redirect_url': '/dashboard/'},
                message=f'Welcome aboard, {user.first_name}!',
                status=201,
            )
        except Exception as e:
            logger.exception('Registration failed: %s', e)
            return json_response(False, message=f'Registration error: {str(e)}', status=500)


# ─────────────────────────────────────────────────────────────
#  AUTH — LOGIN
# ─────────────────────────────────────────────────────────────

@method_decorator(ensure_csrf_cookie, name='dispatch')
class LoginView(View):

    def get(self, request):
        if request.user.is_authenticated:
            return redirect('/dashboard/')
        return render(request, 'accounts/login.html')

    def post(self, request):
        email    = request.POST.get('email', '').strip().lower()
        password = request.POST.get('password', '')

        errors = {}
        if not email:
            errors['email'] = 'Email address is required.'
        if not password:
            errors['password'] = 'Password is required.'
        if errors:
            return json_response(False, {'errors': errors}, status=400)

        user = authenticate(request, username=email, password=password)

        if user is None:
            return json_response(
                False,
                {'errors': {'email': 'No account found with those credentials.'}},
                status=401,
            )
        if not user.is_active:
            return json_response(
                False,
                {'errors': {'email': 'Your account has been deactivated. Contact support.'}},
                status=403,
            )

        login(request, user)
        return json_response(
            True,
            {'redirect_url': '/dashboard/'},
            message=f'Welcome back, {user.first_name}!',
        )


# ─────────────────────────────────────────────────────────────
#  AUTH — LOGOUT  ← was missing entirely
# ─────────────────────────────────────────────────────────────

class LogoutView(LoginRequiredMixin, View):
    login_url = '/login_view/'

    def get(self, request):
        logout(request)
        return redirect('/login_view/')


# ─────────────────────────────────────────────────────────────
#  DASHBOARD
# ─────────────────────────────────────────────────────────────

class DashboardView(LoginRequiredMixin, View):
    login_url = '/login/'

    def get(self, request):
        user = request.user
        orders_qs = Order.objects.filter(user=user)

        # Count uploads across all cart items belonging to this user's carts
        designs_uploaded = CartUpload.objects.filter(
            cart_item__cart__user=user
        ).count()

        context = {
            'user':              user,
            'customer_id':       get_customer_id(user),
            'orders_completed':  orders_qs.filter(status='completed').count(),
            'orders_pending':    orders_qs.filter(status='pending').count(),
            'orders_processing': orders_qs.filter(status__in=['processing', 'printing']).count(),
            'total_orders':      orders_qs.count(),
            'total_spent':       orders_qs.filter(status='completed').aggregate(
                                     total=Sum('total_amount')
                                 )['total'] or 0,
            'designs_uploaded':  designs_uploaded,
            'recent_orders':     orders_qs.order_by('-created_at')[:5],
        }
        return render(request, 'dashboard_pages/index.html', context)

# ─────────────────────────────────────────────────────────────
#  PROFILE
# ─────────────────────────────────────────────────────────────

class ProfileView(LoginRequiredMixin, View):
    login_url = '/login/'

    def get(self, request):
        orders_pending = Order.objects.filter(
            user=request.user, status='pending'
        ).count()
        context = {
            'user':        request.user,
            'customer_id': get_customer_id(request.user),
            'orders_pending': orders_pending,
        }
        return render(request, 'dashboard_pages/profile.html', context)



class ProfileUpdateView(LoginRequiredMixin, View):
    """AJAX — update personal info (name, phone, address)."""
    login_url = '/login/'

    def post(self, request):
        user       = request.user
        first_name = request.POST.get('first_name', '').strip()
        last_name  = request.POST.get('last_name', '').strip()
        phone      = request.POST.get('phone_number', '').strip()
        address    = request.POST.get('address', '').strip()  # ✅ exists on model

        errors = {}
        if not first_name or len(first_name) < 2:
            errors['first_name'] = 'First name must be at least 2 characters.'
        if not last_name or len(last_name) < 2:
            errors['last_name'] = 'Last name must be at least 2 characters.'
        if not phone or len(phone) < 7:
            errors['phone_number'] = 'Please enter a valid phone number.'
        if errors:
            return json_response(False, {'errors': errors}, status=400)

        try:
            user.first_name   = first_name.title()
            user.last_name    = last_name.title()
            user.phone_number = phone
            user.address      = address  # ✅ exists on model
            user.save(update_fields=['first_name', 'last_name', 'phone_number', 'address'])
            return json_response(True, message='Profile updated successfully.')
        except Exception as e:
            logger.exception('Profile update failed: %s', e)
            return json_response(False, message='Could not save changes. Please try again.', status=500)



class ProfileAvatarView(LoginRequiredMixin, View):
    """AJAX — upload profile avatar."""
    login_url = '/login/'

    def post(self, request):
        logger.debug('Avatar upload — FILES: %s', request.FILES)
        logger.debug('Avatar upload — POST: %s', request.POST)
        logger.debug('Avatar upload — Content-Type header: %s', request.content_type)

        avatar_file = request.FILES.get('avatar')
        if not avatar_file:
            logger.warning('Avatar upload — no file in request.FILES')
            return json_response(False, message='No file received.', status=400)

        logger.debug('Avatar upload — file name: %s, size: %s, content_type: %s',
                     avatar_file.name, avatar_file.size, avatar_file.content_type)

        allowed = {'image/jpeg', 'image/png', 'image/webp'}
        if avatar_file.content_type not in allowed:
            return json_response(False, message='Only JPEG, PNG or WebP images are allowed.', status=400)

        if avatar_file.size > 2 * 1024 * 1024:
            return json_response(False, message='Image must be under 2 MB.', status=400)

        try:
            ext      = os.path.splitext(avatar_file.name)[1].lower()
            filename = f'avatars/{request.user.pk}{ext}'
            logger.debug('Avatar upload — saving to: %s', filename)

            # Delete old file if exists to avoid duplicate paths
            if default_storage.exists(filename):
                default_storage.delete(filename)

            path = default_storage.save(filename, ContentFile(avatar_file.read()))
            logger.debug('Avatar upload — saved path: %s', path)
            logger.debug('Avatar upload — full disk path: %s', os.path.join(settings.MEDIA_ROOT, path))
            logger.debug('Avatar upload — file exists on disk: %s', os.path.exists(os.path.join(settings.MEDIA_ROOT, path)))

            user        = request.user
            user.avatar = path
            user.save(update_fields=['avatar'])
            
            avatar_url = default_storage.url(path)
            logger.debug('Avatar upload — served URL: %s', avatar_url)
            
            return json_response(True, {'avatar_url': avatar_url}, message='Avatar updated.')
        except Exception as e:
            logger.exception('Avatar upload failed: %s', e)
            return json_response(False, message='Upload failed. Please try again.', status=500)


class OrdersView(LoginRequiredMixin, View):
    login_url = '/login/'

    def get(self, request):
        orders = Order.objects.filter(user=request.user).order_by('-created_at')

        context = {
            'user':              request.user,
            'customer_id':       get_customer_id(request.user),
            'orders':            orders,
            'total_orders':      orders.count(),
            'orders_pending':    orders.filter(status='pending').count(),
            'orders_processing': orders.filter(status__in=['processing', 'printing']).count(),
            'orders_completed':  orders.filter(status='completed').count(),
        }
        return render(request, 'dashboard_pages/orders.html', context)


class OrderDetailView(LoginRequiredMixin, View):
    login_url = '/login/'

    def get(self, request, order_id):
        order = get_object_or_404(Order, id=order_id, user=request.user)
        context = {
            'user':  request.user,
            'order': order,
        }
        return render(request, 'dashboard_pages/order_detail.html', context)





# ─────────────────────────────────────────────────────────────
#  UPLOAD HISTORY
# ─────────────────────────────────────────────────────────────

class UploadHistoryView(LoginRequiredMixin, View):
    login_url = '/login/'

    def get(self, request):
        user = request.user

        # All uploads across all cart items belonging to this user
        uploads_qs = CartUpload.objects.filter(
            cart_item__cart__user=user
        ).select_related(
            'cart_item__variant__product',
            'cart_item__cart'
        ).order_by('-uploaded_at')

        # Annotate each upload with helpers the template expects
        IMAGE_EXTS = {'png', 'jpg', 'jpeg', 'svg', 'webp', 'gif'}
        uploads = []
        total_bytes = 0

        for upload in uploads_qs:
            fname = os.path.basename(upload.file.name)
            ext   = os.path.splitext(fname)[1].lower().lstrip('.')

            try:
                size_bytes = upload.file.size
            except (FileNotFoundError, OSError):
                size_bytes = 0

            total_bytes += size_bytes

            # Human-readable size
            if size_bytes >= 1_048_576:
                size_label = f'{size_bytes / 1_048_576:.1f} MB'
            elif size_bytes >= 1024:
                size_label = f'{size_bytes / 1024:.0f} KB'
            else:
                size_label = f'{size_bytes} B'

            # Attach computed attrs so the template can use them
            upload.name      = fname
            upload.file_type = ext or 'file'
            upload.size      = size_label
            upload.is_image  = ext in IMAGE_EXTS

            # Friendly label: "Product name — Order #xxxx"
            try:
                product = upload.cart_item.variant.product.name
                order_id = str(upload.cart_item.cart.order.id)[:8].upper()
                upload.context_label = f'{product} — Order #{order_id}'
            except Exception:
                upload.context_label = upload.cart_item.variant.product.name if upload.cart_item.variant_id else ''

            uploads.append(upload)

        storage_limit_mb = 500
        storage_used_mb  = total_bytes / 1_048_576
        storage_percent  = min(int((storage_used_mb / storage_limit_mb) * 100), 100)

        context = {
            'user':            user,
            'orders_pending':  user.carts.filter(
                                   order__status='pending'
                               ).count() if hasattr(user, 'carts') else 0,
            'uploads':         uploads,
            'storage_used':    f'{storage_used_mb:.1f} MB',
            'storage_limit':   f'{storage_limit_mb} MB',
            'storage_percent': storage_percent,
        }
        return render(request, 'dashboard_pages/uploads.html', context)


# ─────────────────────────────────────────────────────────────
#  UPLOAD FILE  (called from cart/order flow, not standalone)
# ─────────────────────────────────────────────────────────────

class UploadFileView(LoginRequiredMixin, View):
    login_url = '/login/'

    ALLOWED_TYPES = {
        'application/pdf',
        'image/png', 'image/jpeg', 'image/svg+xml', 'image/webp',
        'application/postscript',
        'image/vnd.adobe.photoshop',
        'application/octet-stream',
    }
    MAX_SIZE = 30 * 1024 * 1024  # 30 MB

    def post(self, request):
        uploaded     = request.FILES.get('file')
        cart_item_id = request.POST.get('cart_item_id')
        note         = request.POST.get('note', '').strip()

        if not uploaded:
            return json_response(False, message='No file received.', status=400)

        if uploaded.size > self.MAX_SIZE:
            return json_response(False, message='File must be under 30 MB.', status=400)

        if not cart_item_id:
            return json_response(False, message='cart_item_id is required.', status=400)

        # Make sure this cart item belongs to the requesting user
        cart_item = get_object_or_404(
            CartItem,
            id=cart_item_id,
            cart__user=request.user,
            cart__is_active=True,
        )

        try:
            ext      = os.path.splitext(uploaded.name)[1].lower().lstrip('.')
            filename = f'cart_uploads/{request.user.pk}/{uuid.uuid4().hex[:8]}_{uploaded.name}'
            path     = default_storage.save(filename, ContentFile(uploaded.read()))

            cart_upload = CartUpload.objects.create(
                cart_item=cart_item,
                file=path,
                note=note,
            )

            return json_response(True, {
                'upload_id': str(cart_upload.id),
                'file_url':  default_storage.url(path),
                'name':      uploaded.name,
                'size':      f'{uploaded.size / 1024:.0f} KB',
                'ext':       ext,
            }, message='File uploaded successfully.', status=201)

        except Exception as e:
            logger.exception('File upload failed: %s', e)
            return json_response(False, message='Upload failed. Please try again.', status=500)


# ─────────────────────────────────────────────────────────────
#  DELETE UPLOAD
# ─────────────────────────────────────────────────────────────

class DeleteUploadView(LoginRequiredMixin, View):
    login_url = '/login/'

    def post(self, request, file_id):
        try:
            upload = get_object_or_404(
                CartUpload,
                id=file_id,
                cart_item__cart__user=request.user,   # ownership check
            )
            if upload.file and default_storage.exists(upload.file.name):
                default_storage.delete(upload.file.name)
            upload.delete()
            return json_response(True, message='File deleted.')
        except Exception as e:
            logger.exception('Delete upload failed: %s', e)
            return json_response(False, message='Could not delete file.', status=500)





# ─────────────────────────────────────────────────────────────
#  SECURITY
# ─────────────────────────────────────────────────────────────

class SecurityView(LoginRequiredMixin, View):
    login_url = '/login/'

    def get(self, request):
        context = {
            'user':                 request.user,
            'customer_id':          get_customer_id(request.user),
            'last_password_change': getattr(request.user, 'last_password_change', None),
            'other_sessions':       [],
        }
        return render(request, 'dashboard_pages/security.html', context)


class ChangePasswordView(LoginRequiredMixin, View):
    """AJAX — change user password."""
    login_url = '/login/'

    def post(self, request):
        current = request.POST.get('current_password', '')
        new_pw  = request.POST.get('new_password', '')
        confirm = request.POST.get('confirm_password', '')

        errors = {}
        if not current:
            errors['current_password'] = 'Current password is required.'
        if not new_pw or len(new_pw) < 8:
            errors['new_password'] = 'New password must be at least 8 characters.'
        if new_pw != confirm:
            errors['confirm_password'] = 'Passwords do not match.'
        if errors:
            return json_response(False, {'errors': errors}, status=400)

        user = authenticate(request, username=request.user.email, password=current)
        if user is None:
            return json_response(
                False,
                {'errors': {'current_password': 'Current password is incorrect.'}},
                status=401,
            )

        try:
            user.set_password(new_pw)
            if hasattr(user, 'last_password_change'):
                user.last_password_change = timezone.now()
                user.save(update_fields=['password', 'last_password_change'])
            else:
                user.save(update_fields=['password'])

            update_session_auth_hash(request, user)
            return json_response(True, message='Password updated successfully.')
        except Exception as e:
            logger.exception('Password change failed: %s', e)
            return json_response(False, message='Could not update password.', status=500)


class SecurityPreferencesView(LoginRequiredMixin, View):
    """AJAX — save notification / privacy toggles."""
    login_url = '/login/'

    ALLOWED_KEYS = {'order_emails', 'promo_emails', 'whatsapp_notifs'}

    def post(self, request):
        try:
            body  = json.loads(request.body)
            key   = body.get('key')
            value = body.get('value')

            if key not in self.ALLOWED_KEYS:
                return json_response(False, message='Unknown preference key.', status=400)

            user = request.user
            setattr(user, key, bool(value))
            user.save(update_fields=[key])
            return json_response(True, message='Preference saved.')
        except json.JSONDecodeError:
            return json_response(False, message='Invalid request body.', status=400)
        except Exception as e:
            logger.exception('Preference save failed: %s', e)
            return json_response(False, message='Could not save preference.', status=500)


class RevokeSessionView(LoginRequiredMixin, View):
    """AJAX — revoke a specific session by key."""
    login_url = '/login/'

    def post(self, request, session_id):
        try:
            from django.contrib.sessions.models import Session
            session = get_object_or_404(Session, session_key=session_id)

            if session_id == request.session.session_key:
                return json_response(False, message='Cannot revoke your current session.', status=400)

            session.delete()
            return json_response(True, message='Session revoked.')
        except Exception as e:
            logger.exception('Session revoke failed: %s', e)
            return json_response(False, message='Could not revoke session.', status=500)


class DeactivateAccountView(LoginRequiredMixin, View):
    login_url = '/login/'

    def get(self, request):
        try:
            user           = request.user
            user.is_active = False
            user.save(update_fields=['is_active'])
            logout(request)
            return redirect('/login/?deactivated=1')
        except Exception as e:
            logger.exception('Account deactivation failed: %s', e)
            messages.error(request, 'Could not deactivate account. Please contact support.')
            return redirect('security')


class DeleteAccountView(LoginRequiredMixin, View):
    login_url = '/login/'

    def get(self, request):
        try:
            user = request.user
            logout(request)
            user.delete()
            return redirect('/login/?deleted=1')
        except Exception as e:
            logger.exception('Account deletion failed: %s', e)
            messages.error(request, 'Could not delete account. Please contact support.')
            return redirect('security')







# ─────────────────────────────────────────────────────────────
#  Helpers
# ─────────────────────────────────────────────────────────────

def _json_body(request):
    """Safely parse JSON request body; return empty dict on failure."""
    try:
        return json.loads(request.body)
    except (json.JSONDecodeError, ValueError):
        return {}


def _get_client_ip(request):
    forwarded = request.META.get('HTTP_X_FORWARDED_FOR')
    if forwarded:
        return forwarded.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR')


def _send_reset_email(user, code):
    """
    Send the 6-digit reset code to the user.
    Uses Django's send_mail. Configure EMAIL_* settings in settings.py.
    """
    subject = "Your  TSLBRANDS Password Reset Code"

    # Plain-text fallback
    plain_message = (
        f"Hi {user.first_name},\n\n"
        f"Your password reset code is: {code}\n\n"
        f"This code expires in 15 minutes.\n\n"
        f"If you did not request a password reset, you can safely ignore this email.\n\n"
        f"— The  TSLBRANDS Team"
    )

    # HTML email (optional — use render_to_string if you have an email template)
    html_message = f"""
    <div style="font-family:Arial,sans-serif;max-width:480px;margin:0 auto;padding:32px 24px;background:#f4f6f4;">
        <div style="background:#1f6024;border-radius:12px 12px 0 0;padding:24px;text-align:center;">
            <h2 style="color:#fff;margin:0;font-size:22px;"> TSLBRANDS</h2>
            <p style="color:rgba(255,255,255,0.7);margin:6px 0 0;font-size:13px;">Password Reset</p>
        </div>
        <div style="background:#fff;border-radius:0 0 12px 12px;padding:32px 28px;">
            <p style="color:#333;font-size:15px;margin-top:0;">Hi <strong>{user.first_name}</strong>,</p>
            <p style="color:#555;font-size:14px;line-height:1.6;">
                We received a request to reset the password for your  TSLBRANDS account.
                Use the code below to complete the process.
            </p>
            <div style="background:#f4f6f4;border-radius:10px;padding:24px;text-align:center;margin:24px 0;">
                <p style="margin:0 0 6px;font-size:12px;color:#888;text-transform:uppercase;letter-spacing:1px;font-weight:700;">Your reset code</p>
                <p style="margin:0;font-size:38px;font-weight:800;letter-spacing:10px;color:#1f6024;">{code}</p>
            </div>
            <p style="color:#888;font-size:13px;line-height:1.6;">
                ⏱ This code expires in <strong>15 minutes</strong>.<br>
                🔒 Never share this code with anyone.<br>
                If you didn't request this, you can safely ignore this email.
            </p>
            <hr style="border:none;border-top:1px solid #eee;margin:24px 0;">
            <p style="color:#bbb;font-size:11px;text-align:center;margin:0;">
                &copy;  TSLBRANDS · All rights reserved
            </p>
        </div>
    </div>
    """

    try:
        send_mail(
            subject=subject,
            message=plain_message,
            from_email=getattr(settings, 'DEFAULT_FROM_EMAIL', 'noreply@tslbrands.com'),
            recipient_list=[user.email],
            html_message=html_message,
            fail_silently=False,
        )
        return True
    except Exception as e:
        logger.error("Failed to send reset email to %s: %s", user.email, str(e))
        return False


# ─────────────────────────────────────────────────────────────
#  Views
# ─────────────────────────────────────────────────────────────


def password_reset_page(request):
    """Render the password reset HTML page."""
    return render(request, 'auth/Password_reset.html')



def send_reset_code(request):
    """
    POST /password-reset/send-code/
    Body: { "email": "user@example.com" }

    Creates a PasswordResetCode and emails the 6-digit OTP.

    Note: We always return success=True even when the email is not
    found — this prevents user enumeration attacks.
    """
    data  = _json_body(request)
    email = data.get('email', '').strip().lower()

    if not email:
        return JsonResponse({'success': False, 'message': 'Email address is required.'}, status=400)

    try:
        user = TSLUser.objects.get(email=email)
    except TSLUser.DoesNotExist:
        # Return a generic success to prevent email enumeration
        logger.info("Password reset requested for non-existent email: %s", email)
        return JsonResponse({
            'success': True,
            'message': 'If that email is registered, a reset code has been sent.'
        })

    if not user.is_active:
        return JsonResponse({
            'success': True,
            'message': 'If that email is registered, a reset code has been sent.'
        })

    # Rate limiting — check if a code was created in the last 60 seconds
    from django.utils import timezone as tz
    recent = PasswordResetCode.objects.filter(
        user=user,
        created_at__gte=tz.now() - __import__('datetime').timedelta(seconds=60),
        is_used=False,
    ).exists()

    if recent:
        return JsonResponse({
            'success': False,
            'message': 'Please wait 60 seconds before requesting another code.'
        }, status=429)

    # Create the code
    reset_obj = PasswordResetCode.objects.create_code(user)
    reset_obj.request_ip = _get_client_ip(request)
    reset_obj.save(update_fields=['request_ip'])

    # Send the email
    sent = _send_reset_email(user, reset_obj.code)
    if not sent:
        return JsonResponse({
            'success': False,
            'message': 'Failed to send the email. Please try again shortly.'
        }, status=500)

    logger.info("Password reset code sent to %s", email)
    return JsonResponse({
        'success': True,
        'message': 'Reset code sent! Check your inbox.'
    })



def verify_reset_code(request):
    """
    POST /password-reset/verify-code/
    Body: { "email": "user@example.com", "code": "123456" }

    Validates the OTP. On success marks it as verified and returns
    an opaque token used in the next step.
    """
    data  = _json_body(request)
    email = data.get('email', '').strip().lower()
    code  = data.get('code', '').strip()

    if not email or not code:
        return JsonResponse({'success': False, 'message': 'Email and code are required.'}, status=400)

    if len(code) != 6 or not code.isdigit():
        return JsonResponse({'success': False, 'message': 'Enter the 6-digit code from your email.'}, status=400)

    try:
        user = TSLUser.objects.get(email=email)
    except TSLUser.DoesNotExist:
        return JsonResponse({'success': False, 'message': 'Invalid request.'}, status=400)

    reset_obj = PasswordResetCode.objects.get_valid(user=user, code=code)

    if reset_obj is None:
        logger.warning("Failed OTP attempt for %s", email)
        return JsonResponse({
            'success': False,
            'message': 'The code is invalid or has expired. Please request a new one.'
        }, status=400)

    reset_obj.mark_verified()

    logger.info("OTP verified for %s", email)
    return JsonResponse({
        'success': True,
        'message': 'Code verified.',
        'token': reset_obj.token,   # returned to browser, used in next step
    })



def set_new_password(request):
    """
    POST /password-reset/set-password/
    Body: { "email": "...", "token": "...", "password": "..." }

    Sets the new password. Requires the token issued by verify_reset_code.
    """
    data     = _json_body(request)
    email    = data.get('email', '').strip().lower()
    token    = data.get('token', '').strip()
    password = data.get('password', '')

    if not all([email, token, password]):
        return JsonResponse({'success': False, 'message': 'All fields are required.'}, status=400)

    try:
        user = TSLUser.objects.get(email=email)
    except TSLUser.DoesNotExist:
        return JsonResponse({'success': False, 'message': 'Invalid request.'}, status=400)

    reset_obj = PasswordResetCode.objects.get_valid_by_token(user=user, token=token)

    if reset_obj is None:
        return JsonResponse({
            'success': False,
            'message': 'Session expired or invalid. Please start over.'
        }, status=400)

    # Validate password strength via Django's built-in validators
    try:
        validate_password(password, user=user)
    except ValidationError as e:
        return JsonResponse({
            'success': False,
            'message': ' '.join(e.messages)
        }, status=400)

    # Set the new password
    user.set_password(password)
    user.save(update_fields=['password'])

    # Invalidate the reset code
    reset_obj.mark_used()

    # Also invalidate all other pending codes for this user
    PasswordResetCode.objects.filter(user=user, is_used=False).update(is_used=True)

    logger.info("Password successfully reset for %s", email)
    return JsonResponse({
        'success': True,
        'message': 'Your password has been reset successfully.'
    })




def add_to_cart(request):
    if not request.user.is_authenticated:
        return JsonResponse({'success': False, 'error': 'login_required'}, status=401)

    if request.content_type and 'application/json' in request.content_type:
        try:
            data = json.loads(request.body)
        except json.JSONDecodeError:
            return JsonResponse({'success': False, 'error': 'Invalid JSON.'}, status=400)
        files = {}
    else:
        data  = request.POST
        files = request.FILES

    try:
        variant_id    = data.get('variant_id')
        quantity      = max(1, int(data.get('quantity', 1)))
        design_option = data.get('design_option', 'upload')
        note          = data.get('note', '')
    except (ValueError, TypeError):
        return JsonResponse({'success': False, 'error': 'Invalid data.'}, status=400)

    if not variant_id:
        return JsonResponse({'success': False, 'error': 'No variant selected.'}, status=400)

    if design_option not in ('upload', 'hire'):
        return JsonResponse({'success': False, 'error': 'Invalid design option.'}, status=400)

    variant = get_object_or_404(ProductVariant, id=variant_id)

    # Calculate price (add designer fee if hiring)
    DESIGNER_FEE = Decimal('5000.00')
    base_price = variant.price or variant.product.base_price
    if design_option == 'hire':
        base_price = base_price + DESIGNER_FEE

    cart, _ = Cart.objects.get_or_create(user=request.user, is_active=True)

    cart_item, created = CartItem.objects.get_or_create(
        cart=cart,
        variant=variant,
        design_option=design_option,
        defaults={
            'quantity':      quantity,
            'price_at_time': base_price,
        }
    )

    if not created:
        cart_item.quantity += quantity
        cart_item.save()

    # Save uploaded file if present
    uploaded_file = files.get('design_file')
    if uploaded_file and design_option == 'upload':
        CartUpload.objects.create(
            cart_item=cart_item,
            file=uploaded_file,
            note=note,
        )

    cart_count = cart.items.aggregate(total=Sum('quantity'))['total'] or 0

    return JsonResponse({
        'success':    True,
        'message':    f'"{variant.product.name}" added to your cart!',
        'cart_count': cart_count,
        'item_qty':   cart_item.quantity,
    })





def remove_from_cart(request, item_id):
    cart_item = get_object_or_404(CartItem, id=item_id, cart__user=request.user)
    cart_item.delete()
    cart       = Cart.objects.get(user=request.user, is_active=True)
    cart_items = cart.items.all()
    subtotal   = sum(i.price_at_time * i.quantity for i in cart_items)
    cart_count = cart_items.aggregate(total=Sum('quantity'))['total'] or 0
    return JsonResponse({
        'success':     True,
        'cart_count':  cart_count,
        'subtotal':    f'₦{subtotal:,.0f}',
        'cart_empty':  cart_count == 0,
    })





# ─────────────────────────────────────────────────────────────────
#  UPDATE CART ITEM QTY  (POST → JSON)
# ─────────────────────────────────────────────────────────────────

def update_cart_item(request, item_id):
    cart_item = get_object_or_404(CartItem, id=item_id, cart__user=request.user)
    try:
        data     = json.loads(request.body)
        quantity = int(data.get('quantity', 1))
    except (ValueError, TypeError, json.JSONDecodeError):
        return JsonResponse({'success': False, 'error': 'Invalid data.'}, status=400)

    if quantity < 1:
        cart_item.delete()
        removed = True
    else:
        cart_item.quantity = quantity
        cart_item.save()
        removed = False

    cart        = Cart.objects.get(user=request.user, is_active=True)
    cart_items  = cart.items.all()
    subtotal    = sum(i.price_at_time * i.quantity for i in cart_items)
    cart_count  = cart_items.aggregate(total=Sum('quantity'))['total'] or 0
    item_total  = 0 if removed else float(cart_item.price_at_time * quantity)

    return JsonResponse({
        'success':     True,
        'removed':     removed,
        'item_total':  f'₦{item_total:,.0f}',
        'subtotal':    f'₦{subtotal:,.0f}',
        'cart_count':  cart_count,
        'cart_empty':  cart_count == 0,
    })




PAYSTACK_API = 'https://api.paystack.co'


def _paystack_headers():
    return {
        'Authorization': f'Bearer {settings.PAYSTACK_SECRET_KEY}',
        'Content-Type':  'application/json',
    }


# ─────────────────────────────────────────────────────────────────
#  CHECKOUT PAGE  (unchanged)
# ─────────────────────────────────────────────────────────────────
def checkout(request):
    cart = Cart.objects.filter(user=request.user, is_active=True).first()

    if not cart or not cart.items.exists():
        return redirect('cart')

    cart_items = cart.items.select_related('variant__product').all()
    for item in cart_items:
        item.line_total = item.price_at_time * item.quantity

    subtotal = sum(item.line_total for item in cart_items)

    return render(request, 'home/checkout.html', {
        'cart_items': cart_items,
        'subtotal':   subtotal,
    })


# ─────────────────────────────────────────────────────────────────
#  PLACE ORDER
# ─────────────────────────────────────────────────────────────────
def place_order(request):
    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, ValueError):
        return JsonResponse({'success': False, 'error': 'Invalid request.'}, status=400)

    # Validate required billing fields
    required = ['first_name', 'last_name', 'address', 'city', 'state', 'phone', 'email']
    missing  = [f for f in required if not data.get(f, '').strip()]
    if missing:
        return JsonResponse(
            {'success': False, 'error': f"Please fill in: {', '.join(missing)}."},
            status=400
        )

    # Validate payment method against updated PAYMENT_CHOICES
    payment_method = data.get('payment_method')
    if payment_method not in ('paystack', 'bank', 'cod'):
        return JsonResponse(
            {'success': False, 'error': 'Please select a payment method.'},
            status=400
        )

    cart = Cart.objects.filter(user=request.user, is_active=True).first()
    if not cart or not cart.items.exists():
        return JsonResponse({'success': False, 'error': 'Your cart is empty.'}, status=400)

    cart_items = cart.items.select_related('variant__product').all()
    total      = sum(item.price_at_time * item.quantity for item in cart_items)

    ship_different = bool(data.get('ship_different'))

    # ── Create the order ─────────────────────────────────────────
    order = Order.objects.create(
        user           = request.user,
        cart           = cart,
        total_amount   = total,
        status         = 'pending',

        # billing
        first_name     = data['first_name'].strip(),
        last_name      = data['last_name'].strip(),
        company        = data.get('company', '').strip(),
        email          = data['email'].strip(),
        phone          = data['phone'].strip(),
        state          = data['state'].strip(),
        city           = data['city'].strip(),
        address        = data['address'].strip(),
        address2       = data.get('address2', '').strip(),
        order_notes    = data.get('order_notes', '').strip(),

        # payment
        payment_method = payment_method,

        # shipping
        ship_different = ship_different,
        ship_state     = data.get('ship_state', '').strip()   if ship_different else '',
        ship_city      = data.get('ship_city', '').strip()    if ship_different else '',
        ship_address   = data.get('ship_address', '').strip() if ship_different else '',
        ship_address2  = data.get('ship_address2', '').strip() if ship_different else '',
    )

    # ── Copy cart items into order ────────────────────────────────
    for item in cart_items:
        OrderItem.objects.create(
            order         = order,
            product_name  = item.variant.product.name,
            variant_size  = item.variant.size  or '',
            variant_color = item.variant.color or '',
            quantity      = item.quantity,
            price         = item.price_at_time,
        )

    # ── Route by payment method ───────────────────────────────────

    if payment_method in ('paystack', 'bank'):
        # Generate a unique reference tied to this order
        reference = f'ORD-{order.id}-{uuid.uuid4().hex[:8].upper()}'
        order.paystack_ref = reference
        order.save(update_fields=['paystack_ref'])

        # Paystack will redirect customer back here after payment
        callback_url = request.build_absolute_uri(
            f'/payment/verify/?reference={reference}'
        )

        paystack_payload = {
            'email':        data['email'].strip(),
            'amount':       int(total * 100),   # kobo (1 NGN = 100 kobo)
            'reference':    reference,
            'callback_url': callback_url,
            'currency':     'NGN',
            'metadata': {
                'order_id': str(order.id),
                'customer': f"{data['first_name'].strip()} {data['last_name'].strip()}",
                'phone':    data['phone'].strip(),
            },
        }

        # 'bank' restricts Paystack to generate a virtual account number only
        # 'paystack' leaves all channels open (card, USSD, mobile money, etc.)
        if payment_method == 'bank':
            paystack_payload['channels'] = ['bank_transfer']

        try:
            resp      = requests.post(
                f'{PAYSTACK_API}/transaction/initialize',
                json    = paystack_payload,
                headers = _paystack_headers(),
                timeout = 15,
            )
            resp_data = resp.json()
        except requests.RequestException:
            order.delete()   # roll back — don't leave a dangling pending order
            return JsonResponse(
                {'success': False, 'error': 'Payment gateway unreachable. Please try again.'},
                status=502
            )

        if resp_data.get('status'):
            return JsonResponse({
                'success':      True,
                'paystack_url': resp_data['data']['authorization_url'],
            })
        else:
            order.delete()
            return JsonResponse({
                'success': False,
                'error':   resp_data.get('message', 'Could not initialize payment.'),
            }, status=400)

    # ── Pay on Delivery — no gateway ──────────────────────────────
    else:
        cart.is_active = False
        cart.save()

        return JsonResponse({
            'success':      True,
            'paystack_url': None,
            'redirect_url': f'/order-confirmation/{order.id}/',
        })


# ─────────────────────────────────────────────────────────────────
#  PAYMENT VERIFY  (NEW — Paystack redirects here after payment)
# ─────────────────────────────────────────────────────────────────
def payment_verify(request):
    """
    Paystack redirects the customer here after payment attempt.
    URL: /payment/verify/?reference=ORD-<uuid>-XXXXXXXX
    We verify server-side with the SECRET key before marking paid.
    """
    reference = request.GET.get('reference', '').strip()
    if not reference:
        return redirect('home')

    # Look up order by paystack_ref, scoped to the logged-in user
    try:
        order = Order.objects.get(paystack_ref=reference, user=request.user)
    except Order.DoesNotExist:
        return redirect('home')

    # Idempotency — already processed, just send to confirmation
    if order.status == 'paid':
        return redirect('order_confirmation', order_id=order.id)

    # Verify with Paystack using SECRET key (never expose this to frontend)
    try:
        resp      = requests.get(
            f'{PAYSTACK_API}/transaction/verify/{reference}',
            headers = _paystack_headers(),
            timeout = 15,
        )
        resp_data = resp.json()
    except requests.RequestException:
        return redirect('checkout')

    ps = resp_data.get('data', {})

    payment_ok = (
        resp_data.get('status') and
        ps.get('status') == 'success' and
        ps.get('amount') == int(order.total_amount * 100)   # amount integrity check
    )

    if payment_ok:
        order.status           = 'paid'
        order.paystack_paid_at = ps.get('paid_at', '')
        order.paystack_channel = ps.get('channel', '')
        order.save(update_fields=['status', 'paystack_paid_at', 'paystack_channel'])

        # Deactivate the cart now that payment is confirmed
        order.cart.is_active = False
        order.cart.save(update_fields=['is_active'])

        return redirect('order_confirmation', order_id=order.id)

    else:
        order.status = 'payment_failed'
        order.save(update_fields=['status'])
        return redirect('checkout')


# ─────────────────────────────────────────────────────────────────
#  ORDER CONFIRMATION  (unchanged)
# ─────────────────────────────────────────────────────────────────
def order_confirmation(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)
    return render(request, 'home/order_confirmation.html', {'order': order})




def dashboard_order_detail(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)
    return render(request, 'dashboard_pages/order_detail.html', {'order': order})