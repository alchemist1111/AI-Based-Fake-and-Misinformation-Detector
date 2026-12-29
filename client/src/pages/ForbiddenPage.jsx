import TextLink from "../components/ui/TextLink";

export default function ForbiddenPage() {
  return (
    <div className="mx-auto max-w-md py-16 text-center">
      <h1 className="text-2xl font-bold text-slate-900">You do not have access to this page</h1>
      <p className="mt-2 text-sm text-slate-600">
        Your account does not have the permission this page needs. If you think this is a mistake,
        please contact the administrator.
      </p>
      <p className="mt-6 text-sm">
        <TextLink to="/">Go to the dashboard</TextLink>
      </p>
    </div>
  );
}