import {defineConfig} from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({root:'hosted',base:'/',plugins:[react()],build:{outDir:'../hosted-dist',emptyOutDir:true}})
