import Logo from "../components/Logo";
import TextLink from "../components/ui/TextLink";

/** A readable page for long text, such as the terms of use. */
export default function LegalLayout({ title, children }) {
  return (
    <div className="min-h-screen bg-slate-50 px-4 py-10">
      <div className="mx-auto max-w-2xl">
        <div className="mb-6 flex items-center gap-3">
          <Logo />
          <span className="text-lg font-semibold text-slate-900">Fake News Detector</span>
        </div>
        <main className="rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200 sm:p-8">
          <h1 className="text-2xl font-bold text-slate-900">{title}</h1>
          <p className="mt-2 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-900">
            This is a draft for the project. Have it reviewed before the system is opened to the public.
          </p>
          <div className="mt-6 space-y-5 text-sm leading-6 text-slate-700">{children}</div>
        </main>
        <p className="mt-6 text-center text-sm">
          <TextLink to="/register">Back to create account</TextLink>
        </p>
      </div>
    </div>
  );
}

export function Section({ title, children }) {
  return (
    <section>
      <h2 className="mb-1.5 text-base font-semibold text-slate-900">{title}</h2>
      {children}
    </section>
  );
}