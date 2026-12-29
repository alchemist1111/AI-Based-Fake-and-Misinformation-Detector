import LegalLayout, { Section } from "./LegalLayout";

export default function PrivacyPage() {
  return (
    <LegalLayout title="Privacy notice">
      <Section title="What we keep">
        <p>
          Your name and email address, and your password in a scrambled form that nobody can read
          back. If you sign in with Google, we also keep your Google account identifier and the link
          to your profile picture. We keep the text, links and images you submit for checking, and
          the results.
        </p>
      </Section>
      <Section title="Sign-in records">
        <p>
          For security, we record each sign-in attempt with its time, network address and browser
          details (never your password). These records are deleted after one year.
        </p>
      </Section>
      <Section title="Why we use it">
        <p>
          To run your account, give you results, protect the service from misuse and, in an
          anonymous form, to study how well the system works.
        </p>
      </Section>
      <Section title="Who else sees it">
        <p>
          To check a claim, parts of what you submit may be sent to outside services, such as fact
          check databases, web search and a hosted language model. We do not sell your data or use it
          for advertising.
        </p>
      </Section>
      <Section title="Cookies">
        <p>
          We use one cookie that keeps you signed in. It cannot be read by scripts on the page. We do
          not use tracking or advertising cookies.
        </p>
      </Section>
      <Section title="Your choices">
        <p>
          You can ask the administrator to show you, correct or delete your data. Closing your
          account stops all further use of it.
        </p>
      </Section>
    </LegalLayout>
  );
}