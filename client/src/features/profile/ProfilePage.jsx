import ChangePasswordForm from "./ChangePasswordForm";
import ProfileForm from "./ProfileForm";

export default function ProfilePage() {
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-slate-900">Your account</h1>
      <ProfileForm />
      <ChangePasswordForm />
    </div>
  );
}