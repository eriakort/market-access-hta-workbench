# HEMA Workbench accounts and Supabase setup

## Current Supabase project

HEMA Workbench currently uses the existing Supabase project **eriakort's Project**
(ref: `yhzefqoplunmseuwcwku`, region: `eu-west-1`). A dedicated project could not
be created under the organisation's current free-project limit.

**Important shared-project boundary:** this Supabase project already contains
unrelated application tables (including tables used by The Last Sysadmin).
This implementation adds only the prefixed `ma_*` tables below and does not
alter those existing tables. Supabase Auth configuration and the Auth user pool
are project-wide, however: accounts created here exist in the shared Auth pool,
and changing provider settings may affect other applications using this
project. Keep that in mind before changing global Auth settings.

## Guest access and account features

- Continue as guest without creating a Supabase Auth user. Guest progress and workspaces stay in the current Streamlit session only; they are not written to Supabase and are lost when the session ends. Project workspaces can still be exported as JSON.
- Email/password account registration with a username profile handle.
- Email/password sign-in, password reset email and sign-out.
- PKCE OAuth sign-in buttons for Google, Microsoft (Azure) and Yahoo.
- Access-token refresh and server-side verification of the signed-in user.
- OAuth and password-recovery PKCE verifiers are kept in a short-lived,
  one-time server-side transaction cache (15-minute expiry), not in the URL or
  browser session. This works with a single Streamlit app process; multi-worker
  or multi-replica hosting should move this transaction store to shared Redis
  or another shared server-side store before scaling out.
- Per-account persistence for the two original training tracks, HEOR Academy
  stage completion and all five guided HEOR project workspaces.
- Portable JSON export/import remains available for project workspaces.

Password sign-in uses the account's **email address**. The username is a unique
profile handle, not yet an alternative password-login identifier. Supabase's
built-in password grant authenticates by email; implementing username-based
login safely would require a dedicated server-side username-to-account
exchange, not a public database lookup.

Other module-specific state (for example some interview, mock-test and
modelling inputs) remains session-scoped in this first ownership batch. It
should not be described as durable account history until those modules are
migrated too.

The former shared local progress JSON file is no longer read by the app and is not automatically assigned to the first account. It had no authenticated owner, so automatic import could expose one learner's history to another. If a deployment still has a local copy, preserve it separately and import only after confirming its owner.

## Database ownership and security

The migrations create:

- `public.ma_profiles` — username and display-name profile.
- `public.ma_user_progress` — versioned JSON progress payload.
- `public.ma_project_workspaces` — one JSON workspace per user and project.

All three tables have Row Level Security enabled. Anonymous table grants are revoked, and authenticated grants are limited to the operations each table needs. Policies restrict reads and
writes to the row whose `user_id` equals `auth.uid()`, and explicitly reject
anonymous Supabase sessions (this project has anonymous sign-in enabled for
another application). Update policies include both `USING` and `WITH CHECK`
to prevent ownership reassignment.

The Streamlit app uses only the project's publishable key plus the signed-in
user's access token. **Never add the Supabase service-role/secret key to
Streamlit secrets, repository files, or browser-visible code.**

The matching SQL migrations are in `supabase/migrations/`. They were applied
to the existing project and verified: all three `ma_*` tables exist and have
RLS enabled. Existing non-Market-Access tables were not changed.

A Supabase security-advisor check after rollout found no anonymous-access
policy findings on the new `ma_*` tables and confirmed that anonymous table
grants were revoked. It did surface pre-existing findings on unrelated tables
and functions in the shared project, plus disabled leaked-password protection.
Those global/existing items were not changed in this batch to avoid altering
other applications' security models; review them before opening registration
widely. Leaked-password protection is configured at project level and will
affect all applications sharing this Auth project.

## Application secrets

Set these in the Streamlit deployment's Secrets panel (or as environment
variables for another host):

```toml
SUPABASE_URL = "https://yhzefqoplunmseuwcwku.supabase.co"
SUPABASE_PUBLISHABLE_KEY = "sb_publishable_LaLZJVCagHcuBM2G3ZtFxQ_rzUM_FwS"
MARKET_ACCESS_APP_URL = "https://market-access-hta-workbench-yxtldh6qucvmvxgytrh2b2.streamlit.app"
```

The publishable key is designed for client use; the user's JWT and RLS, not
that key, determine which account rows can be accessed. The app has the project
URL and publishable key as defaults, but set the deployment URL explicitly.
For local development use `MARKET_ACCESS_APP_URL = "http://localhost:8501"`.

## Supabase URL configuration

In the Supabase Dashboard for this project:

1. Open **Authentication → URL Configuration**.
2. **Do not change the shared project's global Site URL just for this Workbench.**
   It may be used by other applications in the same Supabase project.
3. Add this exact host-restricted callback pattern to **Redirect URLs**:
   `https://market-access-hta-workbench-yxtldh6qucvmvxgytrh2b2.streamlit.app/**`.
4. For local testing, add `http://localhost:8501/**` only if needed.

The deployed Streamlit hostname is also the code fallback if the secret is
missing. Explicitly setting `MARKET_ACCESS_APP_URL` is still recommended.
The app redirects OAuth responses to that URL plus the one-time state
parameter; Supabase must allow the full host/path pattern, including the query
string. Keep the hostname fixed in production—do not use a wildcard host.
The OAuth provider's own callback remains the exact Supabase callback URI
documented below. Do not change the shared project's global Site URL solely
for this app unless you have checked the impact on other applications.

## Email/password

Under **Authentication → Providers → Email**:

1. Ensure email/password sign-up is enabled.
2. Decide whether email confirmation is required (recommended for production).
3. Confirm the email confirmation and password recovery links return to the
   allowed Workbench URL.
4. Configure a production SMTP provider before inviting a wider user base;
   default test email delivery is rate-limited.

The registration form requires a username (3–32 characters), email and a
password of at least 10 characters. Supabase remains responsible for password
hashing, verification and reset-token validation.

## Google sign-in

1. Create a Web OAuth client in Google Cloud's OAuth consent configuration.
2. Add the deployed app's origin as an authorised JavaScript origin.
3. Add this exact redirect URI to the Google OAuth client:

   `https://yhzefqoplunmseuwcwku.supabase.co/auth/v1/callback`

4. In Supabase **Authentication → Providers → Google**, enable Google and enter
   the Google client ID and client secret.
5. Keep the requested scopes to basic identity: `openid email profile`.

Google setup guide:
https://supabase.com/docs/guides/auth/social-sign-in/auth-google

## Microsoft / Outlook sign-in

1. Register a Web application in Microsoft Entra ID.
2. For personal Outlook/Hotmail accounts as well as organisational accounts,
   choose the supported account type that includes personal Microsoft
   accounts. If the registration is personal-account-only, use the
   `consumers` tenant in the Supabase Azure provider configuration.
3. Add this redirect URI to the Entra application:

   `https://yhzefqoplunmseuwcwku.supabase.co/auth/v1/callback`

4. Create a client secret and configure the client ID and secret under
   Supabase **Authentication → Providers → Azure**.
5. The app requests the `email` scope.

Microsoft setup guide:
https://supabase.com/docs/guides/auth/social-sign-in/auth-azure

## Yahoo sign-in (custom OIDC provider)

Yahoo is not a built-in Supabase social provider, but Supabase supports custom
OIDC providers on the Free plan (up to three custom providers).

1. Create an application in the Yahoo Developer Network.
2. Enable the OpenID Connect `openid`, `profile` and `email` scopes.
3. Use this callback URI in the Yahoo application:

   `https://yhzefqoplunmseuwcwku.supabase.co/auth/v1/callback`

4. In the Supabase project's custom OAuth/OIDC provider configuration, create
   an OIDC provider with:
   - Identifier: `custom:yahoo`
   - Name: `Yahoo`
   - Issuer: `https://api.login.yahoo.com`
   - Scopes: `openid profile email`
   - Client ID and client secret from Yahoo.

5. Save and verify the provider is enabled. HEMA Workbench's Yahoo button uses
   the identifier `custom:yahoo`.

Yahoo's OIDC discovery document is:
https://api.login.yahoo.com/.well-known/openid-configuration

Yahoo setup guide:
https://developer.yahoo.com/oauth2/guide/openid_connect/

Supabase custom provider guide:
https://supabase.com/docs/guides/auth/custom-oauth-providers

## First-login test checklist

Use two separate test accounts and verify:

1. Both can register, confirm email (if enabled), sign in and sign out.
2. Each account sees only its own profile, progress and project workspaces.
3. Account A saves a project draft; Account B cannot see or overwrite it.
4. Refreshing the browser and signing back in restores the saved workspace.
5. An anonymous session cannot read or write any `ma_*` table.
6. Password recovery and each configured OAuth provider return to the Workbench.
7. Existing applications using this Supabase project still work after provider
   configuration changes.

Provider buttons will only work after their corresponding provider credentials
and callback URLs have been configured in the Supabase and provider dashboards.


## OAuth callback reliability and diagnostics

The OAuth callback is processed by the Streamlit app using the Supabase authorization code and the matching PKCE verifier. The verifier is held in a short-lived, one-time transaction store (15-minute expiry), with a same-session fallback. It is never written to application logs. Callback failures now show a bounded provider error or a safe application reference instead of silently returning to the sign-in screen.

The transaction store is process-local. The same-session fallback helps when Streamlit reruns while retaining the browser session, but it does not provide cross-replica durability. If the hosting platform routes the callback to a different process or restarts the app during the 15-minute window, the transaction may be unavailable and the user must retry. A truly multi-replica deployment needs a shared, server-side transaction store (for example Redis or a narrowly scoped server-side Supabase function); do not store PKCE verifiers in browser-visible query parameters or expose a service-role key to the Streamlit client.
