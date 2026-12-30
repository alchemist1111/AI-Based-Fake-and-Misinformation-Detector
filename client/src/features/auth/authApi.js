import { baseApi } from "../../api/baseApi";
import { sessionEnded, sessionStarted, userUpdated } from "./authSlice";

export const authApi = baseApi.injectEndpoints({
  endpoints: (build) => ({
    register: build.mutation({
      query: (body) => ({ url: "/auth/register/", method: "POST", body }),
    }),
    login: build.mutation({
      query: (body) => ({ url: "/auth/login/", method: "POST", body }),
      // On success the session starts here, so every sign-in method behaves the same way
      async onQueryStarted(_arg, { dispatch, queryFulfilled }) {
        try {
          const { data } = await queryFulfilled;
          dispatch(sessionStarted(data));
        } catch {
          // the page shows the error
        }
      },
    }),
    logout: build.mutation({
      query: () => ({ url: "/auth/logout/", method: "POST" }),
      // The person is signed out on this device even if the server could not be reached
      async onQueryStarted(_arg, { dispatch, queryFulfilled }) {
        try {
          await queryFulfilled;
        } catch {
          // reported by useSignOut
        }
        dispatch(sessionEnded());
      },
    }),
    googleNonce: build.mutation({
      query: () => ({ url: "/auth/google/nonce/", method: "POST" }),
    }),
    googleLogin: build.mutation({
      query: (body) => ({ url: "/auth/google/", method: "POST", body }),
      async onQueryStarted(_arg, { dispatch, queryFulfilled }) {
        try {
          const { data } = await queryFulfilled;
          dispatch(sessionStarted(data));
        } catch {
          // the page shows the error
        }
      },
    }),
    getMe: build.query({
        query: () => "/auth/me/",
        async onQueryStarted(_arg, { dispatch, queryFulfilled }) {
          try {
            const { data } = await queryFulfilled;
            dispatch(userUpdated(data));
          } catch {
            // a 401 is handled by the shared request code; other failures keep what we have
          }
        },
    }),
      updateProfile: build.mutation({
        query: (body) => ({ url: "/auth/me/", method: "PATCH", body }),
        async onQueryStarted(_arg, { dispatch, queryFulfilled }) {
          try {
            const { data } = await queryFulfilled;
            dispatch(userUpdated(data));
          } catch {
            // the page shows the error
          }
        },
    }),
    requestPasswordReset: build.mutation({
        query: (body) => ({ url: "/auth/password-reset/request/", method: "POST", body }),
    }),
    confirmPasswordReset: build.mutation({
      query: (body) => ({ url: "/auth/password-reset/confirm/", method: "POST", body }),
    }),
    changePassword: build.mutation({
      query: (body) => ({ url: "/auth/password/change/", method: "POST", body }),
      // The server ends every session and gives this device a new one, so it stays signed in
      async onQueryStarted(_arg, { dispatch, queryFulfilled }) {
        try {
          const { data } = await queryFulfilled;
          dispatch(sessionStarted(data));
        } catch {
          // the page shows the error
        }
      },
    }),
    verifyEmail: build.mutation({
      query: (body) => ({ url: "/auth/verify-email/", method: "POST", body }),
    }),
    resendVerification: build.mutation({
      query: (body) => ({ url: "/auth/resend-verification/", method: "POST", body }),
    }),
  }),
});

export const {
  useRegisterMutation,
  useLoginMutation,
  useLogoutMutation,
  useVerifyEmailMutation,
  useResendVerificationMutation,
  useGetMeQuery,
  useUpdateProfileMutation,
  useRequestPasswordResetMutation,
  useConfirmPasswordResetMutation,
  useChangePasswordMutation,
  useGoogleNonceMutation,
  useGoogleLoginMutation,
} = authApi;