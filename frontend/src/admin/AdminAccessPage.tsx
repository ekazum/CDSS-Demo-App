/* The access tokens: the upload token, which sends a new cdss-data.db from the lab, and the Claude token, which lets Claude count and
choose visits through the cdss-survey MCP. Each does that alone; each is made here and shown once. */
import { useEffect, useRef, useState } from 'react';
import { Form, redirect, useActionData, useLoaderData, useNavigation, type RouteObject } from 'react-router';
import { DemoTexts, type DemoTextKey } from '../demo-texts';
import { AdminApi, type AccessKind, type AccessTokenView, type AccessView } from './admin-api';
import { adminButton, adminPlainButton, fieldLabel, note, panel, panelTitle, rowPlainButton, rowQuietButton } from './admin-parts';
import { AdminPaths } from './admin-paths';
import { DateFormat } from './date-format';

// the words of one kind of token
const words: Record<AccessKind, { title: DemoTextKey; name: DemoTextKey; intro: DemoTextKey; note: DemoTextKey }> = {
	upload: { title: 'admin.access.upload', name: 'admin.access.uploadName', intro: 'admin.access.uploadIntro', note: 'admin.access.note' },
	claude: { title: 'admin.access.claude', name: 'admin.access.claudeName', intro: 'admin.access.claudeIntro', note: 'admin.access.claudeNote' }
};

// New token, asking first while a token is valid (each button has its own key, so that the one clicked is never turned into the
// button that sends: a click would then send without the admin's yes)
function TokenButtons({ kind, madeAt, busy }: { kind: AccessKind; madeAt: string | null | undefined; busy: boolean }) {
	const [asking, setAsking] = useState(false);
	const t = DemoTexts.get;
	const name = t(words[kind].name);
	return (
		<Form method="post" onSubmit={() => setAsking(false)} className="flex flex-wrap items-center gap-2">
			{!madeAt ? (
				<button key="make" type="submit" name="kind" value={kind} disabled={busy} className={adminPlainButton}>{DemoTexts.fill('admin.access.make', { name })}</button>
			) : asking ? (
				<>
					<span key="question" className="text-sm font-medium">{t('admin.access.askNew')}</span>
					<button key="yes" type="submit" name="kind" value={kind} disabled={busy} className={rowPlainButton}>{t('admin.access.yesNew')}</button>
					<button key="cancel" type="button" onClick={() => setAsking(false)} className={rowQuietButton}>{t('admin.access.cancel')}</button>
				</>
			) : (
				<button key="ask" type="button" onClick={() => setAsking(true)} className={adminPlainButton}>{DemoTexts.fill('admin.access.new', { name })}</button>
			)}
		</Form>
	);
}

// one kind of token: when it was made, its buttons, and a token just made, shown once, ready to copy
function TokenPanel({ kind, madeAt, made, busy }: { kind: AccessKind; madeAt: string | null | undefined; made: AccessTokenView | null; busy: boolean }) {
	const [copied, setCopied] = useState(false);
	const tokenField = useRef<HTMLInputElement>(null);
	const t = DemoTexts.get;
	const id = `token-${kind}`;

	// a token just made comes into view, selected, ready to copy
	useEffect(() => {
		setCopied(false);
		if (!made) return;
		tokenField.current?.scrollIntoView({ behavior: 'smooth', block: 'center' });
		tokenField.current?.select();
	}, [made]);

	const copy = () => {
		tokenField.current?.select();
		void navigator.clipboard?.writeText(made?.token ?? '').then(() => setCopied(true), () => undefined);
	};

	return (
		<section className={panel}>
			<h2 className={panelTitle}>{t(words[kind].title)}</h2>
			<div className="text-[15px] leading-normal">{t(words[kind].intro)}</div>
			<div className="text-[15px] text-soft">
				{madeAt ? DemoTexts.fill('admin.access.madeAt', { time: DateFormat.short(madeAt) }) : DemoTexts.fill('admin.access.none', { name: t(words[kind].name) })}
			</div>
			<TokenButtons kind={kind} madeAt={madeAt} busy={busy} />
			<div className="flex flex-col gap-1.5">
				<label htmlFor={id} className={fieldLabel}>{t('admin.access.tokenOnce')}</label>
				<div className="flex gap-2">
					<input
						id={id}
						ref={tokenField}
						type="text"
						readOnly
						value={made?.token ?? ''}
						className="h-11 min-w-0 flex-1 rounded-lg border border-line bg-page px-2.5 font-mono text-sm text-ink focus:outline-2 focus:outline-primary"
					/>
					<button type="button" disabled={!made} onClick={copy} className={adminButton}>{t(copied ? 'admin.access.copied' : 'admin.access.copy')}</button>
				</div>
			</div>
			<div className={note}>{DemoTexts.fill(words[kind].note, { mcp: AdminPaths.mcpAddress() })}</div>
		</section>
	);
}

function AccessScreen() {
	const view = useLoaderData() as AccessView;
	const made = useActionData() as AccessTokenView | null | undefined;
	const busy = useNavigation().state !== 'idle';
	return (
		<>
			<TokenPanel kind="upload" madeAt={view.upload_created_at} made={made?.kind === 'upload' ? made : null} busy={busy} />
			<TokenPanel kind="claude" madeAt={view.claude_created_at} made={made?.kind === 'claude' ? made : null} busy={busy} />
		</>
	);
}

export const adminAccessRoute: RouteObject = {
	path: 'access',
	element: <AccessScreen />,
	// when each token was made; the sign-in when the server refuses the secret
	loader: async () => await AdminApi.access() ?? redirect(AdminPaths.signIn()),
	// a new token of the kind asked, which ends the earlier one; it goes back to the screen, which shows it this once
	action: async ({ request }) => {
		const kind = (await request.formData()).get('kind');
		return kind === 'upload' || kind === 'claude' ? AdminApi.newAccess(kind) : null;
	}
};
