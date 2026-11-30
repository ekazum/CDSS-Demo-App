/* The survey's visits in the order every doctor follows: which visit a case is, its neighbours, and which are open. */
import type { CaseView, SurveyView } from './demo-api';

// what the frame's loader reads for every screen: the doctor's survey state and the survey's visits in order
export type SurveyData = { survey: SurveyView; cases: CaseView[] };

export class VisitOrder {
	// the visit of a case, or undefined for a case outside the survey
	static visit(cases: CaseView[], rowId: number): CaseView | undefined {
		return cases.find(item => item.row_id === rowId);
	}

	// the visit before a case's, or undefined at the first
	static before(cases: CaseView[], rowId: number): CaseView | undefined {
		const at = cases.findIndex(item => item.row_id === rowId);
		return at > 0 ? cases[at - 1] : undefined;
	}

	// the visit after a case's, or undefined at the last
	static after(cases: CaseView[], rowId: number): CaseView | undefined {
		const at = cases.findIndex(item => item.row_id === rowId);
		return at >= 0 ? cases[at + 1] : undefined;
	}

	// a rated visit is open, and so is the first one not rated yet; the visits after it open one by one
	static open(survey: SurveyView, item: CaseView): boolean {
		return item.rated || item.row_id === survey.next_row_id;
	}
}
