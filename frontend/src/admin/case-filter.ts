/* The rows the survey table shows: the survey's visits first in their order, then the others, narrowed by the two filters. */
import type { AdminCaseView } from './admin-api';

export type ShowFilter = 'all' | 'in' | 'out';
export type OutcomeFilter = 'any' | 'positive' | 'negative';

export class CaseFilter {
	static shown(cases: AdminCaseView[], rowIds: number[], show: ShowFilter, outcome: OutcomeFilter): AdminCaseView[] {
		// (a visit outside the list sorts after every visit in it)
		const place = (item: AdminCaseView) => { const at = rowIds.indexOf(item.row_id); return at < 0 ? rowIds.length : at; };
		return cases
			.filter(item => show === 'all' || (show === 'in') === rowIds.includes(item.row_id))
			.filter(item => outcome === 'any' || (outcome === 'positive') === (item.label === 1))
			.sort((a, b) => place(a) - place(b) || a.row_id - b.row_id);
	}
}
