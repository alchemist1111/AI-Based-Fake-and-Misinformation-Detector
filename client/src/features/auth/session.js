import { refreshSession } from "../../api/baseQuery";
import { sessionEnded } from "./authSlice";

/**
 * Runs once when the app loads. If the refresh cookie is still good the person is signed in
 * again without typing anything. Otherwise they are anonymous and see the sign-in page.
 */
export const restoreSession = () => async (dispatch) => {
  const outcome = await refreshSession(dispatch);
  if (outcome !== "ok") dispatch(sessionEnded());
};