from django.urls import path

from . import views

urlpatterns = [
    # Normal user onboarding
    path("register/", views.RegisterView.as_view(), name="register"),
    path("verify-email/", views.VerifyEmailView.as_view(), name="verify-email"),
    path("resend-verification/", views.ResendVerificationView.as_view(), name="resend-verification"),
    
    path("login/", views.LoginView.as_view(), name="login"),
    path("google/", views.GoogleLoginView.as_view(), name="google-login"),
    path("google/nonce/", views.GoogleNonceView.as_view(), name="google-nonce"),
    path("refresh/", views.RefreshView.as_view(), name="refresh"),
    path("logout/", views.LogoutView.as_view(), name="logout"),
    path("me/", views.MeView.as_view(), name="me"),
    
    # Password management
    path("password-reset/request/", views.PasswordResetRequestView.as_view(), name="password-reset-request",),
    path("password-reset/confirm/", views.PasswordResetConfirmView.as_view(), name="password-reset-confirm",),
    path("password/change/", views.PasswordChangeView.as_view(), name="password-change"),
    
    # User management
    path("users/", views.UserListView.as_view(), name="user-list"),
    path("users/<uuid:pk>/", views.UserDetailView.as_view(), name="user-detail"),
    path("users/<uuid:pk>/status/", views.UserStatusView.as_view(), name="user-status"),
    path("users/<uuid:pk>/unlock/", views.UserUnlockView.as_view(), name="user-unlock"),
    path("users/<uuid:pk>/end-sessions/", views.UserEndSessionsView.as_view(), name="user-end-sessions",),
    path("users/<uuid:pk>/resend-invite/", views.UserResendInviteView.as_view(), name="user-resend-invite",),
    
    path("admin/invite/", views.InviteAdminView.as_view(), name="admin-invite"),
    path("admin/accept-invite/", views.AcceptInviteView.as_view(), name="admin-accept-invite"),
]