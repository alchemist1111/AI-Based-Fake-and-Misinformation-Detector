import { baseApi } from "../../api/baseApi";

export const adminApi = baseApi.injectEndpoints({
  endpoints: (build) => ({
    // params: { page, search, role, status, is_email_verified, ordering } (empty ones are left out)
    listUsers: build.query({
      query: (params) => ({ url: "/auth/users/", params }),
      providesTags: ["Users"],
    }),
    setUserStatus: build.mutation({
      query: ({ id, status }) => ({
        url: `/auth/users/${id}/status/`,
        method: "POST",
        body: { status },
      }),
      invalidatesTags: ["Users"],
    }),
    inviteAdmin: build.mutation({
      query: (body) => ({ url: "/auth/admin/invite/", method: "POST", body }),
      invalidatesTags: ["Users"],
    }),
    acceptInvite: build.mutation({
      query: (body) => ({ url: "/auth/admin/accept-invite/", method: "POST", body }),
    }),
  }),
});

export const {
  useListUsersQuery,
  useSetUserStatusMutation,
  useInviteAdminMutation,
  useAcceptInviteMutation,
} = adminApi;