/* What every admin screen sits in: the top bar with the four screens, the ratings download and the sign-out. */
import { NavLink, Outlet, ScrollRestoration, useNavigate, useRevalidator } from 'react-router';
import { DemoTexts } from '../demo-texts';
import { AdminApi } from './admin-api';
import { adminButton, adminPlainButton } from './admin-parts';
import { AdminPaths } from './admin-paths';
import { AdminSession } from './admin-session';
import { FileSave } from './file-save';

const tab = ({ isActive }: { isActive: boolean }) =>
	`inline-flex h-11 items-center rounded-lg px-4 text-[15px] ${isActive ? 'bg-tint font-semibold text-primary-dark' : 'font-medium text-soft hover:text-ink'}`;

export function AdminFrame() {
	const navigate = useNavigate();
	const revalidator = useRevalidator();
	const t = DemoTexts.get;
	// the ratings, saved as a file; when the call fails, the screen's loader runs again, and a refused secret leads to the sign-in
	const download = () => AdminApi.ratingsCsv().then(file => FileSave.save(file, AdminApi.ratingsFile), () => revalidator.revalidate());
	const signOut = () => { AdminSession.close(); navigate(AdminPaths.signIn()); };
	return (
		<div className="flex min-h-screen flex-col">
			<ScrollRestoration />
			<header className="flex flex-wrap items-center justify-between gap-3 border-b border-line bg-white px-6 py-3 max-md:px-4">
				<div className="flex flex-wrap items-center gap-x-5 gap-y-2">
					<span className="text-lg font-semibold">{t('admin.title')}</span>
					<nav aria-label={t('admin.nav')} className="flex gap-1">
						<NavLink to={AdminPaths.doctors()} end className={tab}>{t('admin.nav.doctors')}</NavLink>
						<NavLink to={AdminPaths.survey()} className={tab}>{t('admin.nav.survey')}</NavLink>
						<NavLink to={AdminPaths.ratings()} className={tab}>{t('admin.nav.ratings')}</NavLink>
						<NavLink to={AdminPaths.access()} className={tab}>{t('admin.nav.access')}</NavLink>
					</nav>
				</div>
				<div className="flex flex-wrap gap-2.5">
					<button type="button" onClick={download} className={adminButton}>{t('admin.download')}</button>
					<button type="button" onClick={signOut} className={adminPlainButton}>{t('admin.signOut')}</button>
				</div>
			</header>
			<main className="mx-auto flex w-full max-w-7xl min-w-0 flex-1 flex-col gap-5 px-6 py-5 max-md:px-4">
				<Outlet />
			</main>
		</div>
	);
}
