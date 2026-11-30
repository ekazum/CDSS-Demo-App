/* The ratings: for each visit, the judge's scores of the explanation and each doctor's rating under them. */
import { useState } from 'react';
import { redirect, useLoaderData, type RouteObject } from 'react-router';
import { DemoTexts } from '../demo-texts';
import { chip } from '../parts';
import { AdminApi, type AdminRatingsView, type RatedCaseView } from './admin-api';
import { bodyCell, fieldInput, fieldLabel, headCell, note, panel, panelTitle } from './admin-parts';
import { AdminPaths } from './admin-paths';
import { DateFormat } from './date-format';
import { RatingFilter } from './rating-filter';
import { ScoreFormat } from './score-format';

// one visit: what it is, the judge's row, and a row per doctor
function VisitRatings({ item, rated, doctors }: { item: RatedCaseView; rated: number; doctors: number }) {
	const t = DemoTexts.get;
	return (
		<section className={panel}>
			<div className="flex flex-wrap items-center justify-between gap-2.5">
				<div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
					<h2 className={panelTitle}>{item.position === null ? t('admin.ratings.outside') : DemoTexts.fill('admin.ratings.visit', { position: item.position })}</h2>
					<div className="text-[15px]">{item.age} {item.gender}{item.chief_complaint ? ` · ${item.chief_complaint}` : ''}</div>
					<div className="text-[13px] text-soft">
						{item.row_id} · {t(item.label === 1 ? 'admin.survey.outcome.positive' : 'admin.survey.outcome.negative')}
					</div>
				</div>
				<div className={chip}>{DemoTexts.fill('admin.ratings.ratedBy', { count: rated, total: doctors })}</div>
			</div>
			<div className="overflow-x-auto">
				<table className="w-full min-w-225 table-fixed border-collapse text-[15px]">
					<thead>
						<tr>
							<th className={`${headCell} w-44 pl-3!`}>{t('admin.ratings.rater')}</th>
							<th className={`${headCell} w-32`}>{t('admin.ratings.decisions')}</th>
							<th className={`${headCell} w-32`}>{t('admin.ratings.faithful')}</th>
							<th className={`${headCell} w-32`}>{t('admin.ratings.clinical')}</th>
							<th className={`${headCell} w-32`}>{t('admin.ratings.complete')}</th>
							<th className={headCell}>{t('admin.ratings.review')}</th>
							<th className={`${headCell} w-52`}>{t('admin.ratings.submitted')}</th>
						</tr>
					</thead>
					<tbody>
						<tr className="bg-page">
							<td className={`${bodyCell} pl-3! font-semibold whitespace-nowrap`}>{t('admin.ratings.judge')}</td>
							<td className={bodyCell}>{ScoreFormat.show(null)}</td>
							<td className={bodyCell}>{ScoreFormat.show(item.judge.faithful)}</td>
							<td className={bodyCell}>{ScoreFormat.show(item.judge.clinical)}</td>
							<td className={bodyCell}>{ScoreFormat.show(item.judge.complete)}</td>
							<td className={bodyCell} />
							<td className={bodyCell} />
						</tr>
						{item.ratings.map(rating => (
							<tr key={rating.doctor_id}>
								<td className={`${bodyCell} pl-3! font-semibold whitespace-nowrap`}>{rating.doctor_name}</td>
								<td className={bodyCell}>{ScoreFormat.show(rating.scores.decisions)}</td>
								<td className={bodyCell}>{ScoreFormat.show(rating.scores.faithful)}</td>
								<td className={bodyCell}>{ScoreFormat.show(rating.scores.clinical)}</td>
								<td className={bodyCell}>{ScoreFormat.show(rating.scores.complete)}</td>
								<td className={`${bodyCell} text-soft`} dir="auto">{rating.review ?? ''}</td>
								<td className={`${bodyCell} whitespace-nowrap text-soft`}>{DateFormat.short(rating.submitted_at)}</td>
							</tr>
						))}
					</tbody>
				</table>
			</div>
			{item.ratings.length === 0 && <div className={note}>{t('admin.ratings.noDoctor')}</div>}
		</section>
	);
}

function RatingsScreen() {
	const view = useLoaderData() as AdminRatingsView;
	const [doctorId, setDoctorId] = useState<number | null>(null);
	const [all, setAll] = useState(false);
	const t = DemoTexts.get;
	// (the count of a visit's raters is of every doctor, whichever one the filter shows)
	const raters = new Map(view.cases.map(item => [item.row_id, item.ratings.length]));
	const visits = RatingFilter.shown(view, doctorId, all);
	return (
		<>
			<div className="flex flex-wrap items-end justify-between gap-3">
				<div className="flex flex-wrap items-end gap-3">
					<h1 className="sr-only">{t('admin.ratings.title')}</h1>
					<div className="flex flex-col gap-1.5">
						<label htmlFor="doctor" className={fieldLabel}>{t('admin.ratings.doctor')}</label>
						<select
							id="doctor"
							value={doctorId ?? ''}
							onChange={e => setDoctorId(e.target.value === '' ? null : Number(e.target.value))}
							className={`${fieldInput} w-50`}
						>
							<option value="">{t('admin.ratings.allDoctors')}</option>
							{RatingFilter.doctors(view).map(rater => <option key={rater.doctorId} value={rater.doctorId}>{rater.name}</option>)}
						</select>
					</div>
					<div className="flex flex-col gap-1.5">
						<label htmlFor="visits" className={fieldLabel}>{t('admin.ratings.visits')}</label>
						<select id="visits" value={all ? 'all' : 'rated'} onChange={e => setAll(e.target.value === 'all')} className={`${fieldInput} w-50`}>
							<option value="rated">{t('admin.ratings.visits.rated')}</option>
							<option value="all">{t('admin.ratings.visits.all')}</option>
						</select>
					</div>
				</div>
				<div className={`${note} max-w-130`}>{DemoTexts.fill('admin.ratings.note', { model: view.judge_model })}</div>
			</div>
			{visits.length === 0 && <div className={`${panel} text-[15px] text-soft`}>{t('admin.ratings.none')}</div>}
			{visits.map(item => <VisitRatings key={item.row_id} item={item} rated={raters.get(item.row_id) ?? 0} doctors={view.doctors} />)}
		</>
	);
}

export const adminRatingsRoute: RouteObject = {
	path: 'ratings',
	element: <RatingsScreen />,
	// the visits with the judge's scores and the doctors' ratings; the sign-in when the server refuses the secret
	loader: async () => await AdminApi.ratings() ?? redirect(AdminPaths.signIn())
};
