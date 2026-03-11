from django.urls import path
from . import views

from .views import (
    RegisterView, LoginView, LogoutView,
    DashboardView,
    ProfileView, ProfileUpdateView,ProfileAvatarView,
    OrdersView, OrderDetailView,
    UploadHistoryView, UploadFileView, DeleteUploadView,
    SecurityView, ChangePasswordView, SecurityPreferencesView,
    RevokeSessionView, DeactivateAccountView, DeleteAccountView,
)

urlpatterns = [

    # ── Public pages ────────────────────────────────────────
    path('',           views.home,       name='home'),
    path('home/',      views.home,       name='home'),
    path('about_us/',  views.about_us,   name='about_us'),
    path('products/',  views.products,   name='products'),
    path('products/<slug:slug>/',views.product_detail, name='product_detail'),


    # ── Cart ──────────────────────────────────────────────────────
    path('cart/',                       views.cart,              name='cart'),
    path('cart/add/',                   views.add_to_cart,       name='add_to_cart'),
    path('cart/remove/<uuid:item_id>/', views.remove_from_cart,  name='remove_from_cart'),
    path('cart/update/<uuid:item_id>/', views.update_cart_item,  name='update_cart_item'),

    
    path('checkout/', views.checkout, name='checkout'),
    path('checkout/place-order/', views.place_order, name='place_order'),
    path('order-confirmation/<uuid:order_id>/', views.order_confirmation, name='order_confirmation'),
    path('payment/verify/',views.payment_verify,name='payment_verify'),


    path('contact_us/', views.contact_us, name='contact_us'),
    path('register/',  views.register,   name='register'),
    path('login_view/', views.login_view, name='login_view'),

    # ── Auth ────────────────────────────────────────────────
    path('register/an/account/', RegisterView.as_view(), name='register_an_account'),
    path('login/',               LoginView.as_view(),    name='login_account'),
    path('logout/',              LogoutView.as_view(),   name='logout'),

    # ── Dashboard ───────────────────────────────────────────
    path('dashboard/', DashboardView.as_view(), name='dashboard'),
    path('dashboard/orders/<uuid:order_id>/', views.dashboard_order_detail, name='dashboard_order_detail'),

    # ── Profile ─────────────────────────────────────────────
    path('dashboard/profile/',          ProfileView.as_view(),         name='profile'),
    path('dashboard/profile/update/',   ProfileUpdateView.as_view(),   name='profile_update'),
    path('dashboard/profile/avatar/',   ProfileAvatarView.as_view(),   name='profile_avatar'),

    # ── Orders ──────────────────────────────────────────────
    path('dashboard/orders/',                   OrdersView.as_view(),      name='orders'),
    path('dashboard/orders/<int:order_id>/',    OrderDetailView.as_view(), name='order_detail'),

    # ── Upload History ───────────────────────────────────────
    path('dashboard/uploads/',                      UploadHistoryView.as_view(), name='upload_history'),
    path('dashboard/uploads/upload/',               UploadFileView.as_view(),    name='upload_file'),
    path('dashboard/uploads/delete/<int:file_id>/', DeleteUploadView.as_view(),  name='delete_upload'),

    # ── Security ────────────────────────────────────────────
    path('dashboard/security/',                                   SecurityView.as_view(),            name='security'),
    path('dashboard/security/change-password/',                   ChangePasswordView.as_view(),      name='change_password'),
    path('dashboard/security/preferences/',                       SecurityPreferencesView.as_view(), name='security_preferences'),
    path('dashboard/security/sessions/<str:session_id>/revoke/',  RevokeSessionView.as_view(),       name='revoke_session'),
    path('dashboard/security/deactivate-account/',                DeactivateAccountView.as_view(),   name='deactivate_account'),
    path('dashboard/security/delete-account/',                    DeleteAccountView.as_view(),       name='delete_account'),

    # home password reset 
    path('password-reset/',views.password_reset_page,name='password_reset'),
    path('password-reset/send-code/',views.send_reset_code,name='password_reset_send_code'),
    path('password-reset/verify-code/',views.verify_reset_code,name='password_reset_verify_code'),
    path('password-reset/set-password/',views.set_new_password,name='password_reset_set_password'),
    

]