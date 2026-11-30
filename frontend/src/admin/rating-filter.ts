/* The visits the ratings screen shows: narrowed to one doctor, and to the visits that have a rating. */
import type { AdminRatingsView, RatedCaseView } from './admin-api';

export type Rater = { doctorId: number; name: string };

export class RatingFilter {
	// the doctors who rated a visit, by name
	static doctors(view: AdminRatingsView): Rater[] {
		const names = new Map<number, string>();
		for (const item of view.cases) for (const rating of item.ratings) names.set(rating.doctor_id, rating.doctor_name);
		return [...names].map(([doctorId, name]) => ({ doctorId, name })).sort((a, b) => a.name.localeCompare(b.name));
	}

	// the visits, each with the ratings of the chosen doctor (null: of every doctor); without all, only the visits that then have a rating
	static shown(view: AdminRatingsView, doctorId: number | null, all: boolean): RatedCaseView[] {
		return view.cases
			.map(item => ({ ...item, ratings: item.ratings.filter(rating => doctorId === null || rating.doctor_id === doctorId) }))
			.filter(item => all || item.ratings.length > 0);
	}
}
