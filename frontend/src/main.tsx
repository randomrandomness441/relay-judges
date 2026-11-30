import { createRoot } from 'react-dom/client'
import App from './App'
import ErrorBoundary from './components/ErrorBoundary'
import './styles/base.css'
import './styles/teacher.css'
import './styles/parent.css'
import './styles/student.css'
import './styles/demo.css'
import './styles/app.css'
import './styles/relay.css'

createRoot(document.getElementById('root')!).render(<ErrorBoundary><App /></ErrorBoundary>)
