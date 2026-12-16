import React from 'react'
import {createRoot} from 'react-dom/client'
import {AuthShell} from './auth'
import './style.css'
import './product.css'
createRoot(document.getElementById('root')!).render(<React.StrictMode><AuthShell/></React.StrictMode>)
