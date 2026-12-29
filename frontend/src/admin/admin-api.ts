/* The calls to the backend's admin API (/api/admin/...), each with the admin secret of AdminSession. Its types are the generated schema's. */
import { ApiCall } from '../api-call';
import type { components } from '../api/schema';
import { AdminSession } from './admin-session';

export type DoctorView = components['schemas']['DoctorView'];
export type DoctorsView = components['schemas']['DoctorsView'];
export type DoctorLinkView = components['schemas']['DoctorLinkView'];
export type RunView = components['schemas']['RunView'];
export type AdminCaseView = components['schemas']['AdminCaseView'];
export type AdminSurveyView = components['schemas']['AdminSurveyView'];
export type AdminRatingsView = components['schemas']['AdminRatingsView'];
export type RatedCaseView = components['schemas']['RatedCaseView'];
export type DoctorRatingView = components['schemas']['DoctorRatingView'];
export type AccessKind = components['schemas']['AccessKind'];
export type AccessView = components['schemas']['AccessView'];
export type AccessTokenView = components['schemas']['AccessTokenView'];
export type UploadView = components['schemas']['UploadView'];
// an upload's outcome: the run it brought, or why the server refused it
export type UploadOutcome = { value: UploadView } | { status: number; reasons: string[] };

export class AdminApi {
	// the name the ratings download is saved under
	static readonly ratingsFile = 'ratings.csv';

	// the doctors with their progress and link state; null when the server refuses the secret
	static async doctors(): Promise<DoctorsView | null> {
		return AdminApi.read<DoctorsView>('/admin/doctors');
	}

	// a new doctor with a personal link; the answer carries the link's token, this once
	static async addDoctor(name: string): Promise<DoctorLinkView> {
		return ApiCall.send<DoctorLinkView>(AdminApi.secret(), 'POST', '/admin/doctors', { name });
	}

	// a new link for a doctor, which ends the earlier one
	static async newLink(doctorId: number): Promise<DoctorLinkView> {
		return ApiCall.send<DoctorLinkView>(AdminApi.secret(), 'POST', `/admin/doctors/${doctorId}/link`);
	}

	// a doctor's link ended; the doctor and the ratings stay
	static async revoke(doctorId: number): Promise<void> {
		return ApiCall.done(AdminApi.secret(), 'DELETE', `/admin/doctors/${doctorId}/link`);
	}

	// another name for a doctor; the link, the list and the ratings stay
	static async renameDoctor(doctorId: number, name: string): Promise<void> {
		return ApiCall.done(AdminApi.secret(), 'PUT', `/admin/doctors/${doctorId}/name`, { name });
	}

	// a doctor who has rated nothing removed, with the link and the list
	static async deleteDoctor(doctorId: number): Promise<void> {
		return ApiCall.done(AdminApi.secret(), 'DELETE', `/admin/doctors/${doctorId}`);
	}

	// the run on the server and every visit as the list of a doctor sees it (null: of the first doctor); null when the server refuses
	// the secret
	static async survey(doctorId: string | null): Promise<AdminSurveyView | null> {
		return AdminApi.read<AdminSurveyView>(`/admin/survey${doctorId ? `?doctor_id=${encodeURIComponent(doctorId)}` : ''}`);
	}

	// these visits made the doctor's list, in this order
	static async saveSurvey(doctorId: number, rowIds: number[]): Promise<AdminSurveyView> {
		return ApiCall.send<AdminSurveyView>(AdminApi.secret(), 'PUT', `/admin/survey/${doctorId}`, { row_ids: rowIds });
	}

	// every visit with the judge's scores and each doctor's rating; null when the server refuses the secret
	static async ratings(): Promise<AdminRatingsView | null> {
		return AdminApi.read<AdminRatingsView>('/admin/ratings');
	}

	// the ratings as a CSV file, one row per rating
	static async ratingsCsv(): Promise<Blob> {
		return ApiCall.file(AdminApi.secret(), `/admin/${AdminApi.ratingsFile}`);
	}

	// a new cdss-data.db sent to the server, which keeps its run and makes it active when that is safe
	static async upload(file: File): Promise<UploadOutcome> {
		return ApiCall.sendFile<UploadView>(AdminApi.secret(), '/upload', file);
	}

	// when the valid upload token was made; null when the server refuses the secret
	static async access(): Promise<AccessView | null> {
		return AdminApi.read<AccessView>('/admin/access');
	}

	// a new access token, which ends the earlier one of its kind; the answer carries it, this once
	static async newAccess(kind: AccessKind): Promise<AccessTokenView> {
		return ApiCall.send<AccessTokenView>(AdminApi.secret(), 'POST', `/admin/access/${kind}`);
	}

	// what a screen shows, or null when nobody is signed in or the server refuses the secret (401); a refused secret also ends the
	// session
	private static async read<T>(path: string): Promise<T | null> {
		if (AdminSession.secret() === null) return null;
		const answer = await ApiCall.ask<T>(AdminApi.secret(), 'GET', path, [401]);
		if (answer === null) AdminSession.close();
		return answer;
	}

	private static secret(): string {
		return AdminSession.secret() ?? '';
	}
}
