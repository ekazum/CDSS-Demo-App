/* The rows the survey table shows: the doctor's visits first in their order, then the others the doctor may be given, narrowed by
the four filters;
or every row shown, fewest words first. */
import type { AdminCaseView } from './admin-api';

export type ShowFilter = 'all' | 'in' | 'out';
export type OutcomeFilter = 'any' | 'positive' | 'negative';
// the most words a visit's presentation may hold to be shown; 0 for any length
export type LengthFilter = 0 | 300 | 600;
export type KindFilter = 'any' | 'agent' | 'real' | 'control' | 'reversed' | 'other_tests';
export type RowOrder = 'survey' | 'words';

export class CaseFilter {
	static shown(cases: AdminCaseView[], rowIds: number[], show: ShowFilter, outcome: OutcomeFilter, length: LengthFilter = 0,
		order: RowOrder = 'survey', kind: KindFilter = 'any'): AdminCaseView[] {
		// (a visit outside the list sorts after every visit in it)
		const place = (item: AdminCaseView) => { const at = rowIds.indexOf(item.row_id); return at < 0 ? rowIds.length : at; };
		return cases
			.filter(item => item.offered)
			.filter(item => kind === 'any' || item.kind === kind || item.control_type === kind)
			.filter(item => show === 'all' || (show === 'in') === rowIds.includes(item.row_id))
			.filter(item => outcome === 'any' || (outcome === 'positive') === (item.label === 1))
			.filter(item => length === 0 || item.words <= length)
			.sort((a, b) => (order === 'words' ? a.words - b.words : place(a) - place(b)) || a.row_id - b.row_id);
	}
}
