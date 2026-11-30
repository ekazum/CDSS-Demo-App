/* A patient as the doctor meets them: the presentation and the baseline risk, before any test. */
import { Link, redirect, useLoaderData, useParams, type RouteObject } from 'react-router';
import { DemoPaths } from '../demo-paths';
import { DemoTexts } from '../demo-texts';
import { Heading, mainButton } from '../parts';
import { DemoApi, type SessionView } from './demo-api';
import { column, Presentation, RiskValue, TopLine } from './doctor-parts';

function PatientScreen() {
	const session = useLoaderData() as SessionView;
	const { token = '' } = useParams();
	const t = DemoTexts.get;
	return (
		<div className={column}>
			<TopLine pager to={DemoPaths.home(token)} back={t('patient.back')} rowId={session.row_id} />
			<Heading title={t('patient.title')} intro={t('patient.intro')} />
			<Presentation sections={session.visible} />
			<RiskValue target={session.target_names[0] ?? ''} probs={session.baseline_probs} />
			<Link to={DemoPaths.journey(token, session.session_id)} className={mainButton}>{t('patient.start')}</Link>
		</div>
	);
}

export const patientRoute: RouteObject = {
	path: 'case/:rowId',
	element: <PatientScreen />,
	// a new session on the case: its presentation, with no step revealed; home for a visit outside the survey or not open yet
	loader: async ({ params }) => await DemoApi.start(params.token ?? '', Number(params.rowId)) ?? redirect(DemoPaths.home(params.token ?? ''))
};
