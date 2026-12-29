/* A doctor's list as the admin edits it before saving: the visits in it, in their order. */
import { DemoTexts } from '../demo-texts';
import type { AdminCaseView } from './admin-api';

export class SurveyOrder {
	// the visits of the doctor's stored list, in its order
	static listed(cases: AdminCaseView[]): number[] {
		return cases
			.filter(item => item.position !== null)
			.sort((a, b) => (a.position ?? 0) - (b.position ?? 0))
			.map(item => item.row_id);
	}

	// the list with a visit put in at the end, or taken out
	static toggled(rowIds: number[], rowId: number): number[] {
		return rowIds.includes(rowId) ? rowIds.filter(listed => listed !== rowId) : [...rowIds, rowId];
	}

	// the list with a visit moved one place up (-1) or down (1)
	static moved(rowIds: number[], rowId: number, by: -1 | 1): number[] {
		const from = rowIds.indexOf(rowId);
		const to = from + by;
		if (from < 0 || to < 0 || to >= rowIds.length) return rowIds;
		const list = [...rowIds];
		[list[from], list[to]] = [list[to], list[from]];
		return list;
	}

	// a visit's place in the list, from 1, or null outside it
	static position(rowIds: number[], rowId: number): number | null {
		const at = rowIds.indexOf(rowId);
		return at < 0 ? null : at + 1;
	}

	// the visits of the list whose outcome is positive
	static positive(cases: AdminCaseView[], rowIds: number[]): number {
		return cases.filter(item => item.label === 1 && rowIds.includes(item.row_id)).length;
	}

	// what a visit is, and for a control which one, in words
	static kind(item: AdminCaseView): string {
		if (item.control_type === 'reversed') return DemoTexts.get('admin.survey.kind.reversed');
		if (item.control_type === 'other_tests') return DemoTexts.get('admin.survey.kind.otherTests');
		return item.kind;
	}

	// whether the list holds another case of the same patient visit, under another target
	static clashes(cases: AdminCaseView[], rowIds: number[], item: AdminCaseView): boolean {
		return cases.some(other => other.visit === item.visit && other.row_id !== item.row_id && rowIds.includes(other.row_id));
	}

	// whether two lists hold the same visits in the same order
	static same(one: number[], other: number[]): boolean {
		return one.length === other.length && one.every((rowId, at) => rowId === other[at]);
	}
}
