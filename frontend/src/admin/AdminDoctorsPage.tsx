/* The doctors: each one's progress and link, a new link or its end, a name edited, a doctor deleted, and a new doctor with a personal link. */
import { useEffect, useRef, useState } from 'react';
import { Form, redirect, useActionData, useLoaderData, useNavigation, type RouteObject } from 'react-router';
import { DemoTexts } from '../demo-texts';
import { AdminApi, type DoctorLinkView, type DoctorsView, type DoctorView } from './admin-api';
import {
	adminButton, adminPlainButton, bodyCell, fieldError, fieldInput, fieldLabel, headCell, LinkState, note, panel, panelTitle, ProgressBar,
	rowPlainButton, rowQuietButton, rowWarnButton, Tile
} from './admin-parts';
import { AdminPaths } from './admin-paths';
import { DateFormat } from './date-format';
import { DoctorCheck } from './doctor-check';
import { DoctorStats } from './doctor-stats';

// the change to a doctor that waits for the admin's yes, or for the new name
type Asked = { doctorId: number; intent: 'link' | 'revoke' | 'delete' | 'name' };

// the question each change asks, its yes, and the look of the yes
const questions = {
	link: { ask: 'admin.doctors.askNewLink', yes: 'admin.doctors.yesNewLink', look: rowPlainButton },
	revoke: { ask: 'admin.doctors.askRevoke', yes: 'admin.doctors.yesRevoke', look: rowWarnButton },
	delete: { ask: 'admin.doctors.askDelete', yes: 'admin.doctors.yesDelete', look: rowWarnButton }
} as const;

const check = new DoctorCheck();

// a doctor's row buttons: New link and Revoke, each asking first while the doctor holds a valid link, Edit name, which opens a field, and
// Delete, which always asks and is there only while the doctor has rated nothing (each button has its own key, so that the one clicked
// is never turned into the button that sends: a click would then send without the admin's yes)
function DoctorButtons({ doctor, asked, ask, busy }: { doctor: DoctorView; asked: Asked | null; ask: (asked: Asked | null) => void; busy: boolean }) {
	const t = DemoTexts.get;
	const mine = asked?.doctorId === doctor.doctor_id ? asked : null;
	return (
		<Form method="post" onSubmit={() => ask(null)} className="flex flex-wrap items-center gap-2">
			<input type="hidden" name="doctor_id" value={doctor.doctor_id} />
			{mine?.intent === 'name' ? (
				<>
					<input
						key="name"
						name="name"
						type="text"
						required
						pattern=".*\S.*"
						title={t('admin.doctors.noName')}
						maxLength={80}
						defaultValue={doctor.name}
						autoFocus
						aria-label={t('admin.doctors.newName')}
						className={`${fieldInput} w-50`}
					/>
					<button key="save" type="submit" name="intent" value="name" disabled={busy} className={rowPlainButton}>{t('admin.doctors.saveName')}</button>
					<button key="cancel" type="button" onClick={() => ask(null)} className={rowQuietButton}>{t('admin.doctors.cancel')}</button>
				</>
			) : mine ? (
				<>
					<span key="question" className="text-sm font-medium">{t(questions[mine.intent].ask)}</span>
					<button key="yes" type="submit" name="intent" value={mine.intent} disabled={busy} className={questions[mine.intent].look}>
						{t(questions[mine.intent].yes)}
					</button>
					<button key="cancel" type="button" onClick={() => ask(null)} className={rowQuietButton}>{t('admin.doctors.cancel')}</button>
				</>
			) : doctor.link_valid ? (
				<>
					<button key="ask-link" type="button" onClick={() => ask({ doctorId: doctor.doctor_id, intent: 'link' })} className={rowPlainButton}>{t('admin.doctors.newLink')}</button>
					<button key="ask-revoke" type="button" onClick={() => ask({ doctorId: doctor.doctor_id, intent: 'revoke' })} className={rowWarnButton}>{t('admin.doctors.revoke')}</button>
				</>
			) : (
				<button key="link" type="submit" name="intent" value="link" disabled={busy} className={rowPlainButton}>{t('admin.doctors.newLink')}</button>
			)}
			{!mine && (
				<button key="ask-name" type="button" onClick={() => ask({ doctorId: doctor.doctor_id, intent: 'name' })} className={rowPlainButton}>{t('admin.doctors.editName')}</button>
			)}
			{!mine && doctor.last_rating_at === null && (
				<button key="ask-delete" type="button" onClick={() => ask({ doctorId: doctor.doctor_id, intent: 'delete' })} className={rowWarnButton}>{t('admin.doctors.delete')}</button>
			)}
		</Form>
	);
}

function DoctorsScreen() {
	const view = useLoaderData() as DoctorsView;
	const made = useActionData() as DoctorLinkView | null | undefined;
	const busy = useNavigation().state !== 'idle';
	const [asked, setAsked] = useState<Asked | null>(null);
	const [errors, setErrors] = useState<Record<string, string>>({});
	const [copied, setCopied] = useState(false);
	const addForm = useRef<HTMLFormElement>(null);
	const linkField = useRef<HTMLInputElement>(null);
	const t = DemoTexts.get;
	const of = (count: number, total: number) => DemoTexts.fill('admin.of', { count, total });
	const link = made ? AdminPaths.doctorLink(made.token) : '';

	// a link just made comes into view, selected, ready to copy, and the add form is empty again
	useEffect(() => {
		setCopied(false);
		if (!made) return;
		addForm.current?.reset();
		linkField.current?.scrollIntoView({ behavior: 'smooth', block: 'center' });
		linkField.current?.select();
	}, [made]);

	const copy = () => {
		linkField.current?.select();
		void navigator.clipboard?.writeText(link).then(() => setCopied(true), () => undefined);
	};

	return (
		<>
			<div className="grid grid-cols-3 gap-4 max-md:grid-cols-1">
				<Tile label={t('admin.doctors.validLinks')} value={of(DoctorStats.validLinks(view), view.doctors.length)} />
				<Tile label={t('admin.doctors.surveyVisits')} value={String(view.total)} />
				<Tile label={t('admin.doctors.ratings')} value={of(DoctorStats.ratings(view), DoctorStats.possible(view))} />
			</div>

			<section className={panel}>
				<h1 className={panelTitle}>{t('admin.doctors.title')}</h1>
				{view.doctors.length === 0 ? <div className="text-[15px] text-soft">{t('admin.doctors.none')}</div> : (
					<div className="overflow-x-auto">
						<table className="w-full min-w-190 border-collapse text-[15px]">
							<thead>
								<tr>
									<th className={headCell}>{t('admin.doctors.doctor')}</th>
									<th className={headCell}>{t('admin.doctors.progress')}</th>
									<th className={headCell}>{t('admin.doctors.lastRating')}</th>
									<th className={headCell}>{t('admin.doctors.link')}</th>
									<th className={headCell}>{t('admin.doctors.change')}</th>
								</tr>
							</thead>
							<tbody>
								{view.doctors.map(doctor => (
									<tr key={doctor.doctor_id}>
										<td className={`${bodyCell} font-semibold whitespace-nowrap`}>{doctor.name}</td>
										<td className={bodyCell}><ProgressBar rated={doctor.rated} total={doctor.total} /></td>
										<td className={`${bodyCell} whitespace-nowrap text-soft`}>
											{doctor.last_rating_at ? DateFormat.short(doctor.last_rating_at) : t('admin.doctors.noRating')}
										</td>
										<td className={bodyCell}><LinkState valid={doctor.link_valid} /></td>
										<td className={bodyCell}><DoctorButtons doctor={doctor} asked={asked} ask={setAsked} busy={busy} /></td>
									</tr>
								))}
							</tbody>
						</table>
					</div>
				)}
				<div className={note}>{t('admin.doctors.tableNote')}</div>
			</section>

			<section className={panel}>
				<h2 className={panelTitle}>{t('admin.doctors.add')}</h2>
				<div className="flex flex-wrap items-end gap-3">
					<Form
						method="post"
						ref={addForm}
						noValidate
						className="flex flex-wrap items-end gap-3"
						onSubmit={e => {
							const found = check.check(e.currentTarget);
							setErrors(found);
							if (Object.keys(found).length > 0) e.preventDefault();
						}}
					>
						<div className="flex flex-col gap-1.5">
							<label htmlFor="name" className={fieldLabel}>{t('admin.doctors.name')}</label>
							<input
								id="name"
								name="name"
								type="text"
								maxLength={80}
								placeholder={t('admin.doctors.namePlace')}
								aria-describedby={errors.name ? 'name-error' : undefined}
								onChange={() => setErrors({})}
								className={`${fieldInput} w-50`}
							/>
						</div>
						<button type="submit" name="intent" value="add" disabled={busy} className={adminPlainButton}>{t('admin.doctors.create')}</button>
					</Form>
					<div className="flex min-w-0 flex-[1_1_20rem] flex-col gap-1.5">
						<label htmlFor="newlink" className={fieldLabel}>
							{made ? DemoTexts.fill('admin.doctors.linkFor', { name: made.name }) : t('admin.doctors.linkOnce')}
						</label>
						<div className="flex gap-2">
							<input
								id="newlink"
								ref={linkField}
								type="text"
								readOnly
								value={link}
								className="h-11 min-w-0 flex-1 rounded-lg border border-line bg-page px-2.5 font-mono text-sm text-ink focus:outline-2 focus:outline-primary"
							/>
							<button type="button" disabled={!made} onClick={copy} className={adminButton}>{t(copied ? 'admin.doctors.copied' : 'admin.doctors.copy')}</button>
						</div>
					</div>
				</div>
				{errors.name && <div id="name-error" role="alert" className={fieldError}>{errors.name}</div>}
				<div className={note}>{t('admin.doctors.addNote')}</div>
			</section>
		</>
	);
}

export const adminDoctorsRoute: RouteObject = {
	index: true,
	element: <DoctorsScreen />,
	// the doctors with their progress; the sign-in when the server refuses the secret
	loader: async () => await AdminApi.doctors() ?? redirect(AdminPaths.signIn()),
	// a doctor added, a new link made, a link ended, a name edited, or a doctor deleted; a new link's token goes back to the screen, which shows it this once
	action: async ({ request }) => {
		const form = await request.formData();
		const doctorId = Number(form.get('doctor_id'));
		switch (form.get('intent')) {
			case 'add': return AdminApi.addDoctor(String(form.get('name') ?? '').trim());
			case 'link': return AdminApi.newLink(doctorId);
			case 'revoke': await AdminApi.revoke(doctorId); return null;
			case 'name': await AdminApi.renameDoctor(doctorId, String(form.get('name') ?? '').trim()); return null;
			case 'delete': await AdminApi.deleteDoctor(doctorId); return null;
			default: return null;
		}
	}
};
