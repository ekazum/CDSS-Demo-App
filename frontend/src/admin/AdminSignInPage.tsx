/* The admin's sign-in: the admin secret, checked by the first call it is sent with. */
import { Form, redirect, useActionData, useNavigation, type RouteObject } from 'react-router';
import { DemoTexts } from '../demo-texts';
import { AdminApi } from './admin-api';
import { adminButton, fieldError, fieldInput, fieldLabel, note } from './admin-parts';
import { AdminPaths } from './admin-paths';
import { AdminSession } from './admin-session';

function SignInScreen() {
	const refused = (useActionData() as { refused: boolean } | undefined)?.refused ?? false;
	const busy = useNavigation().state !== 'idle';
	const t = DemoTexts.get;
	return (
		<div className="flex min-h-screen items-center justify-center p-6">
			<Form method="post" className="flex w-full max-w-sm flex-col gap-4 rounded-xl border border-line bg-white p-7">
				<div className="flex flex-col gap-1.5">
					<h1 className="m-0 text-[22px] font-semibold">{t('admin.title')}</h1>
					<div className="text-sm leading-normal text-soft">{t('admin.signIn.intro')}</div>
				</div>
				<div className="flex flex-col gap-1.5">
					<label htmlFor="secret" className={fieldLabel}>{t('admin.signIn.secret')}</label>
					<input
						id="secret"
						name="secret"
						type="password"
						autoComplete="current-password"
						required
						autoFocus
						aria-describedby={refused ? 'secret-error' : undefined}
						className={fieldInput}
					/>
					{refused && <div id="secret-error" role="alert" className={fieldError}>{t('admin.signIn.refused')}</div>}
				</div>
				<button type="submit" disabled={busy} className={adminButton}>{t(busy ? 'admin.signIn.sending' : 'admin.signIn.submit')}</button>
				<div className={note}>{t('admin.signIn.note')}</div>
			</Form>
		</div>
	);
}

export const adminSignInRoute: RouteObject = {
	path: 'sign-in',
	element: <SignInScreen />,
	// a signed-in admin goes on to the doctors screen
	loader: () => AdminSession.secret() === null ? null : redirect(AdminPaths.doctors()),
	// the secret taken for this tab and tried: the doctors screen when the server accepts it, else the screen's message (the refused
	// call has ended the session again)
	action: async ({ request }) => {
		AdminSession.open(String((await request.formData()).get('secret') ?? ''));
		return await AdminApi.doctors() === null ? { refused: true } : redirect(AdminPaths.doctors());
	}
};
