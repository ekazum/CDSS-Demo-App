import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

// the built files go to dist: index.html, and its scripts and styles under assets; the backend serves both. While developing, the
// server calls go on to the backend
export default defineConfig({
	plugins: [tailwindcss(), react()],
	server: { proxy: { '/api': 'http://127.0.0.1:8010' } }
});
