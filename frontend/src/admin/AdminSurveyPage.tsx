/* The visits of each doctor: the run on the server, the upload of a new run, the doctor picked, every visit that doctor may be given
with its place in the doctor's list, and the list as the admin saves it. */
import { useEffect, useRef, useState } from 'react';
import { Form, redirect, useActionData, useLoaderData, useNavigation, useRevalidator, useSearchParams, type RouteObject } from 'react-router';
import { DemoTexts } from '../demo-texts';
import { chip, smallLabel } from '../parts';
import { AdminApi, type AdminSurveyView } from './admin-api';
import { adminButton, adminPlainButton, bodyCell, fieldInput, fieldLabel, headCell, note, panel, panelTitle } from './admin-parts';
import { AdminPaths } from './admin-paths';
import { CaseFilter, type KindFilter, type LengthFilter, type OutcomeFilter, type RowOrder, type ShowFilter } from './case-filter';
import { SurveyOrder } from './survey-order';

const arrow = 'flex size-11 cursor-pointer items-center justify-center rounded-lg border border-primary bg-white text-primary-dark hover:border-primary-dark disabled:cursor-default disabled:border-line disabled:bg-page disabled:text-muted';

// an arrow of a row: the visit one place up or down in the list
function MoveButton({ label, up, disabled, onClick }: { label: string; up: boolean; disabled: boolean; onClick: () => void }) {
	return (
		<button type="button" aria-label={label} title={label} disabled={disabled} onClick={onClick} className={arrow}>
			<svg aria-hidden="true" width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
				<path d={up ? 'M3 10l5-5 5 5' : 'M3 6l5 5 5-5'} />
			</svg>
		</button>
	);
}

// a fact of the run, under its label
function RunFact({ label, value }: { label: string; value: string }) {
	return (
		<div className="flex min-w-0 flex-col gap-0.5">
			<div className={smallLabel}>{label}</div>
			<div className="text-[15px] break-words">{value}</div>
		</div>
	);
}

// a new run sent from this browser: the file chosen and sent, and the server's answer shown; the screen then reads the server again,
// so a run that became active shows at once, and a refused secret leads to the sign-in
function UploadPanel() {
	const revalidator = useRevalidator();
	const [file, setFile] = useState<File | null>(null);
	const [sending, setSending] = useState(false);
	const [message, setMessage] = useState<{ text: string; good: boolean } | null>(null);
	const field = useRef<HTMLInputElement>(null);
	const t = DemoTexts.get;

	const send = async () => {
		if (!file) return;
		setSending(true);
		setMessage(null);
		try {
			const outcome = await AdminApi.upload(file);
			if ('value' in outcome) {
				const run = outcome.value;
				setMessage(run.active
					? { good: true, text: DemoTexts.fill('admin.upload.active', { label: run.run_label, visits: run.visits, positive: run.positive }) }
					: { good: false, text: DemoTexts.fill('admin.upload.kept', { label: run.run_label, reason: run.reason ?? '' }) });
				setFile(null);
				if (field.current) field.current.value = '';
			} else {
				setMessage({ good: false, text: DemoTexts.fill('admin.upload.refused', { reasons: outcome.reasons.join('; ') || `HTTP ${outcome.status}` }) });
			}
			await revalidator.revalidate();
		} catch {
			setMessage({ good: false, text: t('admin.upload.failed') });
		} finally {
			setSending(false);
		}
	};

	return (
		<section className={panel}>
			<h2 className={panelTitle}>{t('admin.upload.title')}</h2>
			<div className="flex flex-wrap items-end gap-3">
				<div className="flex min-w-0 flex-col gap-1.5">
					<label htmlFor="datafile" className={fieldLabel}>{t('admin.upload.file')}</label>
					<input
						id="datafile"
						ref={field}
						type="file"
						accept=".db"
						onChange={e => { setFile(e.target.files?.[0] ?? null); setMessage(null); }}
						className="max-w-full text-[15px] file:mr-3 file:h-11 file:cursor-pointer file:rounded-[10px] file:border file:border-solid file:border-primary file:bg-white file:px-4 file:text-[15px] file:font-semibold file:text-primary-dark"
					/>
				</div>
				<button type="button" disabled={!file || sending} onClick={() => void send()} className={adminButton}>
					{t(sending ? 'admin.upload.sending' : 'admin.upload.send')}
				</button>
			</div>
			{message && <div role="status" className={`text-[15px] leading-normal font-medium ${message.good ? 'text-primary-dark' : 'text-note-ink'}`}>{message.text}</div>}
			<div className={note}>{t('admin.upload.note')}</div>
		</section>
	);
}

function SurveyScreen() {
	const view = useLoaderData() as AdminSurveyView;
	const busy = useNavigation().state !== 'idle';
	const { run, cases, doctors } = view;
	const failed = useActionData() as { failed: true } | null | undefined;
	const [, setSearch] = useSearchParams();
	const stored = SurveyOrder.listed(cases);
	const [rowIds, setRowIds] = useState(stored);
	const [show, setShow] = useState<ShowFilter>('all');
	const [outcome, setOutcome] = useState<OutcomeFilter>('any');
	const [length, setLength] = useState<LengthFilter>(0);
	const [order, setOrder] = useState<RowOrder>('survey');
	const [kind, setKind] = useState<KindFilter>('any');
	const t = DemoTexts.get;

	// the doctor's stored list, as read at first again after a save, and for another doctor, is the list on the screen
	useEffect(() => setRowIds(SurveyOrder.listed(view.cases)), [view]);

	const rows = CaseFilter.shown(cases, rowIds, show, outcome, length, order, kind);
	const changed = !SurveyOrder.same(rowIds, stored);
	const doctor = doctors.find(item => item.doctor_id === view.doctor_id);
	const taken = cases.filter(item => !item.offered).length;
	const positive = SurveyOrder.positive(cases, rowIds);

	return (
		<>
			<section className={panel}>
				<h2 className={panelTitle}>{t('admin.survey.run')}</h2>
				<div className="grid grid-cols-[repeat(auto-fit,minmax(15rem,1fr))] gap-x-6 gap-y-3.5">
					<RunFact label={t('admin.survey.runLabel')} value={run.run_label} />
					<RunFact label={t('admin.survey.target')} value={run.target_name} />
					<RunFact
						label={t('admin.survey.visits')}
						value={DemoTexts.fill('admin.survey.visitsValue', { visits: run.visits, positive: run.positive, negative: run.visits - run.positive })}
					/>
					<RunFact label={t('admin.survey.explainer')} value={run.explainer_model} />
					<RunFact label={t('admin.survey.judge')} value={run.judge_model} />
					<RunFact label={t('admin.survey.commit')} value={run.cdss_commit} />
				</div>
			</section>

			<UploadPanel />

			<section className={panel}>
				<div className="flex flex-wrap items-end justify-between gap-3">
					<div className="flex flex-wrap items-end gap-3">
						<h1 className="sr-only">{t('admin.survey.title')}</h1>
						<div className="flex flex-col gap-1.5">
							<label htmlFor="doctor" className={fieldLabel}>{t('admin.survey.doctor')}</label>
							<select
								id="doctor"
								value={view.doctor_id ?? ''}
								disabled={busy || changed || doctors.length === 0}
								onChange={e => setSearch({ doctor: e.target.value })}
								className={`${fieldInput} w-70`}
							>
								{doctors.map(item => (
									<option key={item.doctor_id} value={item.doctor_id}>{DemoTexts.fill('admin.survey.doctorOption', { name: item.name, visits: item.visits })}</option>
								))}
							</select>
						</div>
						<div className={chip}>
							{DemoTexts.fill('admin.survey.inSurvey', { count: rowIds.length, positive, negative: rowIds.length - positive })}
						</div>
					</div>
					<Form method="post" className="flex gap-2">
						<input type="hidden" name="doctor_id" value={view.doctor_id ?? ''} />
						{rowIds.map(rowId => <input key={rowId} type="hidden" name="row_id" value={rowId} />)}
						{changed && <button type="button" disabled={busy} onClick={() => setRowIds(stored)} className={adminPlainButton}>{t('admin.survey.discard')}</button>}
						<button type="submit" disabled={busy || !changed} className={adminButton}>
							{t(busy ? 'admin.survey.saving' : 'admin.survey.save')}
						</button>
					</Form>
				</div>
				{!doctor && <div className="text-[15px] font-medium text-note-ink">{t('admin.survey.noDoctors')}</div>}
				{changed && <div className={note}>{t('admin.survey.unsaved')}</div>}
				{failed && <div role="alert" className="text-[15px] font-medium text-note-ink">{t('admin.survey.failed')}</div>}

				<div className="flex flex-wrap items-end gap-3">
					<div className="flex flex-col gap-1.5">
						<label htmlFor="show" className={fieldLabel}>{t('admin.survey.show')}</label>
						<select id="show" value={show} onChange={e => setShow(e.target.value as ShowFilter)} className={`${fieldInput} w-50`}>
							<option value="all">{t('admin.survey.show.all')}</option>
							<option value="in">{t('admin.survey.show.in')}</option>
							<option value="out">{t('admin.survey.show.out')}</option>
						</select>
					</div>
					<div className="flex flex-col gap-1.5">
						<label htmlFor="outcome" className={fieldLabel}>{t('admin.survey.outcome')}</label>
						<select id="outcome" value={outcome} onChange={e => setOutcome(e.target.value as OutcomeFilter)} className={`${fieldInput} w-50`}>
							<option value="any">{t('admin.survey.outcome.any')}</option>
							<option value="positive">{t('admin.survey.outcome.positive')}</option>
							<option value="negative">{t('admin.survey.outcome.negative')}</option>
						</select>
					</div>
					<div className="flex flex-col gap-1.5">
						<label htmlFor="kind" className={fieldLabel}>{t('admin.survey.kind')}</label>
						<select id="kind" value={kind} onChange={e => setKind(e.target.value as KindFilter)} className={`${fieldInput} w-50`}>
							<option value="any">{t('admin.survey.kind.any')}</option>
							<option value="agent">{t('admin.survey.kind.agent')}</option>
							<option value="real">{t('admin.survey.kind.real')}</option>
							<option value="control">{t('admin.survey.kind.control')}</option>
							<option value="reversed">{t('admin.survey.kind.reversed')}</option>
							<option value="other_tests">{t('admin.survey.kind.otherTests')}</option>
						</select>
					</div>
					<div className="flex flex-col gap-1.5">
						<label htmlFor="length" className={fieldLabel}>{t('admin.survey.length')}</label>
						<select id="length" value={length} onChange={e => setLength(Number(e.target.value) as LengthFilter)} className={`${fieldInput} w-50`}>
							<option value={0}>{t('admin.survey.length.any')}</option>
							<option value={300}>{t('admin.survey.length.300')}</option>
							<option value={600}>{t('admin.survey.length.600')}</option>
						</select>
					</div>
					<div className="flex flex-col gap-1.5">
						<label htmlFor="order" className={fieldLabel}>{t('admin.survey.order')}</label>
						<select id="order" value={order} onChange={e => setOrder(e.target.value as RowOrder)} className={`${fieldInput} w-50`}>
							<option value="survey">{t('admin.survey.order.survey')}</option>
							<option value="words">{t('admin.survey.order.words')}</option>
						</select>
					</div>
				</div>

				<div className="overflow-x-auto">
					<table className="w-full min-w-260 border-collapse text-[15px]">
						<thead>
							<tr>
								<th className={headCell}>{t('admin.survey.col.in')}</th>
								<th className={headCell}>{t('admin.survey.col.position')}</th>
								<th className={headCell}>{t('admin.survey.col.visit')}</th>
								<th className={headCell}>{t('admin.survey.col.target')}</th>
								<th className={headCell}>{t('admin.survey.kind')}</th>
								<th className={headCell}>{t('admin.survey.col.patient')}</th>
								<th className={headCell}>{t('admin.survey.col.complaint')}</th>
								<th className={headCell}>{t('admin.survey.col.panels')}</th>
								<th className={headCell}>{t('admin.survey.col.steps')}</th>
								<th className={headCell}>{t('admin.survey.col.words')}</th>
								<th className={headCell}>{t('admin.survey.outcome')}</th>
								<th className={headCell}>{t('admin.survey.col.ratedBy')}</th>
								<th className={headCell}>{t('admin.survey.col.move')}</th>
							</tr>
						</thead>
						<tbody>
							{rows.map(item => {
								const position = SurveyOrder.position(rowIds, item.row_id);
								const clash = position === null && SurveyOrder.clashes(cases, rowIds, item);
								return (
									<tr key={item.row_id} className={`h-15 ${position === null ? 'text-soft' : ''}`}>
										<td className={bodyCell}>
											<input
												type="checkbox"
												checked={position !== null}
												disabled={clash}
												title={clash ? t('admin.survey.clash') : undefined}
												onChange={() => setRowIds(SurveyOrder.toggled(rowIds, item.row_id))}
												aria-label={DemoTexts.fill('admin.survey.inLabel', { rowId: item.row_id })}
												className="block size-5 cursor-pointer accent-primary disabled:cursor-default"
											/>
										</td>
										<td className={`${bodyCell} ${position === null ? '' : 'font-semibold'}`}>{position ?? t('admin.survey.outside')}</td>
										<td className={`${bodyCell} text-soft`}>{item.row_id}</td>
										<td className={bodyCell}>{item.target}</td>
										<td className={bodyCell}>{SurveyOrder.kind(item)}</td>
										<td className={`${bodyCell} whitespace-nowrap`}>{item.age} {item.gender}</td>
										<td className={bodyCell}>{item.chief_complaint ?? ''}</td>
										<td className={bodyCell}>{item.panels_recorded}</td>
										<td className={bodyCell}>{item.step_count}</td>
										<td className={bodyCell}>{item.words}</td>
										<td className={`${bodyCell} whitespace-nowrap`}>{t(item.label === 1 ? 'admin.survey.outcome.positive' : 'admin.survey.outcome.negative')}</td>
										<td className={`${bodyCell} whitespace-nowrap`}>{t(item.rated_by > 0 ? 'admin.survey.rated.yes' : 'admin.survey.rated.no')}</td>
										<td className={bodyCell}>
											{position !== null && (
												<div className="flex gap-1.5">
													<MoveButton
														up
														label={DemoTexts.fill('admin.survey.up', { rowId: item.row_id })}
														disabled={position === 1}
														onClick={() => setRowIds(SurveyOrder.moved(rowIds, item.row_id, -1))}
													/>
													<MoveButton
														up={false}
														label={DemoTexts.fill('admin.survey.down', { rowId: item.row_id })}
														disabled={position === rowIds.length}
														onClick={() => setRowIds(SurveyOrder.moved(rowIds, item.row_id, 1))}
													/>
												</div>
											)}
										</td>
									</tr>
								);
							})}
						</tbody>
					</table>
				</div>
				{rows.length === 0 && <div className="text-[15px] text-soft">{t('admin.survey.noRows')}</div>}
				{taken > 0 && <div className={note}>{DemoTexts.fill('admin.survey.taken', { count: taken })}</div>}
				<div className={note}>{t('admin.survey.note')}</div>
			</section>
		</>
	);
}

export const adminSurveyRoute: RouteObject = {
	path: 'survey',
	element: <SurveyScreen />,
	// the run and the visits, for the doctor the address names; the sign-in when the server refuses the secret
	loader: async ({ request }) => await AdminApi.survey(new URL(request.url).searchParams.get('doctor')) ?? redirect(AdminPaths.signIn()),
	// the doctor's list saved: the visits in the order the form lists them; a refusal, as when another doctor was given one of the visits
	// meanwhile, is told on the screen, which then shows the lists as they are
	action: async ({ request }) => {
		const form = await request.formData();
		try {
			await AdminApi.saveSurvey(Number(form.get('doctor_id')), form.getAll('row_id').map(Number));
			return null;
		} catch {
			return { failed: true };
		}
	}
};
