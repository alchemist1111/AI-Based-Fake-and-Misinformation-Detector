import TextLink from "../components/ui/TextLink";
import AuthLayout from "../features/auth/components/AuthLayout";

export default function NotFoundPage() {
  return (
    <AuthLayout title="Page not found" subtitle="The page you are looking for does not exist.">
      <TextLink to="/">Go to the start page</TextLink>
    </AuthLayout>
  );
}