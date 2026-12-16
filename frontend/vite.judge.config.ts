import {defineConfig} from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
 root: 'judge',
 base: './',
 plugins: [react()],
 build: {outDir: '../judge-dist', emptyOutDir: true},
})
