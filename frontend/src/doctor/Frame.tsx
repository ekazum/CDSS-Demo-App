/* What every screen sits in: the top bar with the application's name and the doctor's. */
import { Link, Outlet, ScrollRestoration, useLoaderData, useParams } from 'react-router';
import { DemoPaths } from '../demo-paths';
import { DemoTexts } from '../demo-texts';
import { chip } from '../parts';
import type { SurveyData } from './visit-order';

export function Frame() {
	const { survey } = useLoaderData() as SurveyData;
	const { token = '' } = useParams();
	return (
		<div className="flex min-h-screen flex-col">
			<ScrollRestoration />
			<header className="flex items-center justify-between gap-3 border-b border-line bg-white px-6 py-3 max-md:px-4">
				<Link to={DemoPaths.home(token)} className="text-lg font-semibold text-ink">{DemoTexts.get('frame.title')}</Link>
				<span className={chip}>{survey.doctor_name}</span>
			</header>
			<main className="mx-auto flex w-full max-w-6xl min-w-0 flex-1 flex-col px-6 py-5 max-md:px-4">
				<Outlet />
			</main>
		</div>
	);
}
