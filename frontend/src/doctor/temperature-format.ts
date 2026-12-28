/* Temperatures as the doctor reads them: CDSS records them in Fahrenheit, the survey shows Celsius. Display only. */

// a body temperature in Fahrenheit, as "98.6°F", "98.6 °F", "98.6 F" or "98.6 degrees Fahrenheit"
const fahrenheit = /(\d{2,3}(?:\.\d+)?)\s*(?:°\s*F\b|degrees?\s+F(?:ahrenheit)?\b|F\b)/g;
// the range a body temperature in Fahrenheit falls in; any other number is left as it is
const lowest = 80;
const highest = 115;

export class TemperatureFormat {
	// the text with each body temperature in Fahrenheit written in Celsius, one decimal
	static celsius(text: string): string {
		return text.replace(fahrenheit, (match: string, value: string) => {
			const degrees = Number(value);
			if (degrees < lowest || degrees > highest) return match;
			return `${((degrees - 32) * 5 / 9).toFixed(1)} °C`;
		});
	}
}
