import { baseApi } from "../../api/baseApi";

export const authApi = baseApi.injectEndpoints({
  endpoints: (build) => ({
    register: build.mutation({
      query: (body) => ({ url: "/auth/register/", method: "POST", body }),
    }),
    verifyEmail: build.mutation({
      query: (body) => ({ url: "/auth/verify-email/", method: "POST", body }),
    }),
    resendVerification: build.mutation({
      query: (body) => ({ url: "/auth/resend-verification/", method: "POST", body }),
    }),
  }),
});

export const { useRegisterMutation, useVerifyEmailMutation, useResendVerificationMutation } =
  authApi;