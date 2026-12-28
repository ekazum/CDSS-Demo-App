/* The words of a presentation section as the doctor reads them. Display only, the content as CDSS recorded it: the discharge
and diagnosis histories are named as earlier admissions and visits, and each summary in the discharge history is marked previous,
so that neither reads as the current visit; ICD codes are left out of the diagnoses they label. */
import { DemoTexts } from '../demo-texts';
import type { SectionView } from './demo-api';
import { TemperatureFormat } from './temperature-format';

// the name CDSS gives the section of earlier discharge summaries, and the label each summary in it starts with
const dischargeSection = 'discharge history';
const summaryLabel = /DISCHARGE SUMMARY:/g;
// the names CDSS gives the section of earlier diagnoses
const diagnosisSections = ['diag history', 'diagnosis history'];
// an ICD code before its diagnosis, as in "ICD-10 I495: Sick sinus syndrome"
const icdCode = /\s*ICD-(?:9|10)\s+[A-Z0-9.]+:\s*/;

export class SectionWords {
	static heading(section: SectionView): string {
		if (SectionWords.isDischarge(section)) return DemoTexts.get('section.dischargeHistory');
		if (diagnosisSections.includes(SectionWords.name(section))) return DemoTexts.get('section.diagnosisHistory');
		return section.display_name;
	}

	static text(section: SectionView): string | null {
		if (section.text === null) return null;
		const text = TemperatureFormat.celsius(SectionWords.withoutCodes(section.text));
		return SectionWords.isDischarge(section) ? text.replace(summaryLabel, DemoTexts.get('section.previousSummary')) : text;
	}

	// the diagnoses of a text that labels them with ICD codes, one after another; any other text as it is
	private static withoutCodes(text: string): string {
		const parts = text.split(icdCode).map(part => part.trim()).filter(part => part !== '');
		return icdCode.test(text) ? parts.join('; ') : text;
	}

	private static isDischarge(section: SectionView): boolean {
		return SectionWords.name(section) === dischargeSection;
	}

	private static name(section: SectionView): string {
		return section.display_name.trim().toLowerCase();
	}
}
