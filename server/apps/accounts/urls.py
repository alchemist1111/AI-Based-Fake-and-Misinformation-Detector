from django.urls import path

from . import views

urlpatterns = [
    path("register/", views.RegisterView.as_view(), name="register"),
    path("verify-email/", views.VerifyEmailView.as_view(), name="verify-email"),
    path("resend-verification/", views.ResendVerificationView.as_view(), name="resend-verification"),
    
    path("login/", views.LoginView.as_view(), name="login"),
    path("google/", views.GoogleLoginView.as_view(), name="google-login"),
    path("google/nonce/", views.GoogleNonceView.as_view(), name="google-nonce"),
    path("refresh/", views.RefreshView.as_view(), name="refresh"),
    path("logout/", views.LogoutView.as_view(), name="logout"),
    path("me/", views.MeView.as_view(), name="me"),
    
    path("password-reset/request/", views.PasswordResetRequestView.as_view(), name="password-reset-request",),
    path("password-reset/confirm/", views.PasswordResetConfirmView.as_view(), name="password-reset-confirm",),
    path("password/change/", views.PasswordChangeView.as_view(), name="password-change"),
    
    path("admin/invite/", views.InviteAdminView.as_view(), name="admin-invite"),
    path("admin/accept-invite/", views.AcceptInviteView.as_view(), name="admin-accept-invite"),
]