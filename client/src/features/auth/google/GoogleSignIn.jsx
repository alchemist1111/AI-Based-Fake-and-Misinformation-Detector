import { useCallback, useEffect, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { parseApiError } from "../../../api/errors";
import Alert from "../../../components/ui/Alert";
import Button from "../../../components/ui/Button";
import Checkbox from "../../../components/ui/Checkbox";
import TextLink from "../../../components/ui/TextLink";
import { GOOGLE_CLIENT_ID } from "../../../config";
import OrDivider from "../components/OrDivider";
import { useGoogleLoginMutation, useGoogleNonceMutation } from "../authApi";
import { loadGoogle } from "./loadGoogle";

/**
 * "Continue with Google". Google gives us a signed token; the server checks it (and the
 * single-use nonce it handed out first) and answers like a normal sign-in.
 *
 * A Google account that is new to us must accept the terms first. The server then answers
 * `terms_not_accepted`, we ask for the checkbox, and we send the same token again.
 *
 * `text` is "signin_with" or "signup_with" (the words on Google's button).
 */
export default function GoogleSignIn({ text = "signin_with" }) {
  const navigate = useNavigate();
  const location = useLocation();
  const from = location.state?.from?.pathname ?? "/";

  const buttonRef = useRef(null);
  const termsRef = useRef(null);
  const mounted = useRef(false);
  const preparing = useRef(null);
  const submitRef = useRef(null);

  const [status, setStatus] = useState("loading"); // loading | ready | unavailable
  const [message, setMessage] = useState(null);
  const [pending, setPending] = useState(null); // the Google token waiting for the terms
  const [accepted, setAccepted] = useState(false);
  const [termsError, setTermsError] = useState(null);
  const [getNonce] = useGoogleNonceMutation();
  const [googleLogin, { isLoading }] = useGoogleLoginMutation();

  // Gets a fresh nonce and draws Google's button. Called once at the start, and again after any
  // failure that used the nonce up. Two calls at once share one run, so the nonce cookie and the
  // nonce given to Google always match.
  const prepare = useCallback(() => {
    if (preparing.current) return preparing.current;
    preparing.current = (async () => {
      try {
        const [gsi, nonceResult] = await Promise.all([loadGoogle(), getNonce()]);
        if (nonceResult.error) throw new Error("nonce");
        if (!mounted.current) return;
        gsi.initialize({
          client_id: GOOGLE_CLIENT_ID,
          nonce: nonceResult.data.nonce,
          callback: (response) => submitRef.current?.(response.credential, false),
          auto_select: false,
          cancel_on_tap_outside: true,
        });
        const container = buttonRef.current;
        container.innerHTML = "";
        const width = Math.min(400, Math.max(200, container.clientWidth || 320));
        gsi.renderButton(container, { theme: "outline", size: "large", text, width });
        setStatus("ready");
      } catch {
        if (mounted.current) setStatus("unavailable");
      } finally {
        preparing.current = null;
      }
    })();
    return preparing.current;
  }, [getNonce, text]);

  useEffect(() => {
    mounted.current = true;
    if (GOOGLE_CLIENT_ID) prepare();
    return () => {
      mounted.current = false;
    };
  }, [prepare]);

  async function submit(credential, acceptTerms) {
    setMessage(null);
    const result = await googleLogin({ credential, accept_terms: acceptTerms });
    if (!result.error) {
      navigate(from, { replace: true });
      return;
    }
    const error = parseApiError(result.error);
    if (error.code === "terms_not_accepted") {
      setPending(credential); // the nonce is kept, so the same token can be sent again
      return;
    }
    // Any other answer used the nonce up: show why, and get a new one for the next try
    setPending(null);
    setAccepted(false);
    setMessage(error.message);
    prepare();
  }
  useEffect(() => {
    submitRef.current = submit; // Google calls back later, so it must reach the newest version
  });

  useEffect(() => {
    if (pending) termsRef.current?.focus();
  }, [pending]);

  function confirmTerms(event) {
    event.preventDefault();
    if (!accepted) {
      setTermsError("You must accept the terms of use and the privacy notice.");
      termsRef.current?.focus();
      return;
    }
    setTermsError(null);
    submit(pending, true);
  }

  function cancelTerms() {
    setPending(null);
    setAccepted(false);
    setTermsError(null);
    prepare();
  }

  if (!GOOGLE_CLIENT_ID) return null;

  return (
    <div>
      <OrDivider />
      <div className="space-y-3">
        {message && <Alert variant="error">{message}</Alert>}
        {status === "unavailable" && (
          <p className="text-center text-sm text-slate-600">
            Google sign-in is not available right now. You can sign in with your email and password.
          </p>
        )}
        {status === "loading" && (
          <p className="text-center text-sm text-slate-500" role="status">
            Loading Google sign-in…
          </p>
        )}

        <div
          ref={buttonRef}
          hidden={Boolean(pending)}
          className="flex min-h-11 justify-center"
          aria-busy={isLoading || undefined}
        />

        {pending && (
          <form
            onSubmit={confirmTerms}
            noValidate
            className="space-y-3 rounded-lg border border-slate-200 p-4"
          >
            <p className="text-sm text-slate-700">
              This Google account is new here. To create your account, please accept the terms.
            </p>
            <Checkbox
              ref={termsRef}
              name="accept_terms"
              checked={accepted}
              error={termsError}
              onChange={(event) => {
                setAccepted(event.target.checked);
                setTermsError(null);
              }}
              label={
                <>
                  I accept the{" "}
                  <TextLink to="/terms" target="_blank">
                    terms of use
                  </TextLink>{" "}
                  and the{" "}
                  <TextLink to="/privacy" target="_blank">
                    privacy notice
                  </TextLink>
                  .
                </>
              }
            />
            <div className="flex gap-3">
              <Button type="submit" loading={isLoading}>
                Create account with Google
              </Button>
              <Button variant="ghost" onClick={cancelTerms} disabled={isLoading}>
                Cancel
              </Button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}