import { baseApi } from "../../api/baseApi";
import { sessionEnded, sessionStarted } from "./authSlice";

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
} = authApi;