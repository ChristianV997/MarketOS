import { useEffect, useId, useRef, useState, type FormEvent } from "react";
import { KeyRound, LogOut } from "lucide-react";
import {
  onAuthTokenProviderChange,
  readAuthToken,
  setAuthTokenProvider,
} from "@/lib/authToken";

const VISIBLE_ASCII = /^[\x21-\x7e]+$/;

/**
 * In-memory operator bearer-token control.
 *
 * Security invariants:
 * - Token lives strictly in an ephemeral JS closure passed to `setAuthTokenProvider`.
 * - Never touches browser storage, cookies, URLs, or console logs.
 * - Input field (`type="password"`, `autoComplete="off"`) clears immediately on apply/cancel.
 * - Signing out or replacing the token triggers `onAuthTokenProviderChange`, wiping
 *   every workspace query, WebSocket store, runtime buffer, and local report state.
 */
export function OperatorSessionControl() {
  const inputId = useId();
  const inputRef = useRef<HTMLInputElement>(null);
  const [hasToken, setHasToken] = useState(false);
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState("");
  const [validationNote, setValidationNote] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const sync = () => {
      void readAuthToken().then((token) => {
        if (active) setHasToken(Boolean(token));
      });
    };
    sync();
    const unsubscribe = onAuthTokenProviderChange(sync);
    return () => {
      active = false;
      unsubscribe();
    };
  }, []);

  useEffect(() => {
    if (editing) {
      inputRef.current?.focus();
    }
  }, [editing]);

  function openEditor() {
    setDraft("");
    setValidationNote(null);
    setEditing(true);
  }

  function closeEditor() {
    setDraft("");
    setValidationNote(null);
    setEditing(false);
  }

  function applyToken(event: FormEvent) {
    event.preventDefault();
    const trimmed = draft.trim();
    setDraft("");
    if (!trimmed || !VISIBLE_ASCII.test(trimmed)) {
      setValidationNote("Enter a single visible-ASCII bearer token (no spaces).");
      return;
    }
    const frozenToken = trimmed;
    setValidationNote(null);
    setEditing(false);
    setAuthTokenProvider(() => frozenToken);
  }

  function signOut() {
    setDraft("");
    setValidationNote(null);
    setEditing(false);
    setAuthTokenProvider(null);
  }

  if (editing) {
    return (
      <form
        onSubmit={applyToken}
        className="flex items-center gap-1.5"
        aria-label="In-memory operator bearer session"
      >
        <label htmlFor={inputId} className="sr-only">
          Bearer token (held in memory only)
        </label>
        <input
          ref={inputRef}
          id={inputId}
          type="password"
          autoComplete="off"
          spellCheck={false}
          value={draft}
          onChange={(event) => {
            setDraft(event.target.value);
            if (validationNote) setValidationNote(null);
          }}
          onKeyDown={(event) => {
            if (event.key === "Escape") {
              event.stopPropagation();
              closeEditor();
            }
          }}
          placeholder="Bearer token (memory only)"
          className="h-7 w-36 sm:w-44 rounded border border-zinc-700 bg-zinc-950 px-2 text-xs text-zinc-100 placeholder:text-zinc-500 focus-visible:outline focus-visible:outline-2 focus-visible:outline-indigo-400"
        />
        <button
          type="submit"
          className="h-7 rounded bg-indigo-500/20 border border-indigo-400/40 px-2 text-[11px] font-medium text-indigo-200 hover:bg-indigo-500/30 focus-visible:outline focus-visible:outline-2 focus-visible:outline-indigo-400"
        >
          Apply
        </button>
        <button
          type="button"
          onClick={closeEditor}
          className="h-7 rounded border border-zinc-700 px-2 text-[11px] text-zinc-300 hover:bg-zinc-800 focus-visible:outline focus-visible:outline-2 focus-visible:outline-indigo-400"
        >
          Cancel
        </button>
        {validationNote && (
          <span role="alert" className="text-[11px] text-amber-300">
            {validationNote}
          </span>
        )}
      </form>
    );
  }

  return (
    <div className="flex items-center gap-1.5" data-testid="operator-session-control">
      <button
        type="button"
        onClick={openEditor}
        aria-label={hasToken ? "Switch in-memory operator session token" : "Set in-memory operator session token"}
        className="inline-flex h-7 items-center gap-1 rounded border border-white/[0.08] bg-white/[0.02] px-2 text-[11px] text-zinc-300 hover:bg-white/[0.06] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-400"
      >
        <KeyRound size={12} aria-hidden="true" className={hasToken ? "text-emerald-400" : "text-zinc-500"} />
        <span>{hasToken ? "Switch session" : "Sign in (token)"}</span>
      </button>
      {hasToken && (
        <button
          type="button"
          onClick={signOut}
          aria-label="Sign out and clear workspace memory"
          className="inline-flex h-7 items-center gap-1 rounded border border-rose-500/30 bg-rose-500/10 px-2 text-[11px] text-rose-200 hover:bg-rose-500/20 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-400"
        >
          <LogOut size={12} aria-hidden="true" />
          <span className="hidden sm:inline">Sign out</span>
        </button>
      )}
    </div>
  );
}
