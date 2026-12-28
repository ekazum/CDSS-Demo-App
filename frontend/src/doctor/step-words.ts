/* The words of a journey step: its small label and its heading. */
import { DemoTexts } from '../demo-texts';
import type { StepView } from './demo-api';

export class StepWords {
	// the small label over a step, by its kind and its number of tests
	static label(step: StepView): string {
		if (step.kind === 'consult') return DemoTexts.get('step.consult');
		if (step.kind === 'stop') return DemoTexts.get('step.stop');
		return DemoTexts.get(step.tests.length === 1 ? 'step.test' : 'step.tests');
	}

	// the heading of a step: its number for a step of tests, or the title of its kind
	static heading(step: StepView): string {
		if (step.kind === 'consult') return DemoTexts.get('step.consultTitle');
		if (step.kind === 'stop') return DemoTexts.get('step.stopTitle');
		return DemoTexts.fill('step.number', { number: step.index });
	}
}
