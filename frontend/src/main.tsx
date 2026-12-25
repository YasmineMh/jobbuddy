import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { createBrowserRouter, RouterProvider } from 'react-router'
import { Layout } from './components/Layout'
import { Companies } from './pages/Companies'
import { History } from './pages/History'
import { Jobs } from './pages/Jobs'
import { Overview } from './pages/Overview'
import { Runs } from './pages/Runs'
import { Settings } from './pages/Settings'
import { Skills } from './pages/Skills'
import { Targets } from './pages/Targets'
import { Setup } from './pages/Profile'
import './styles.css'

const saved = localStorage.getItem('jobbuddy-theme')
if (saved) document.documentElement.dataset.theme = saved

const queryClient = new QueryClient({
  defaultOptions: { queries: { staleTime: 30_000, refetchOnWindowFocus: false, retry: 1 } },
})

const router = createBrowserRouter([
  {
    element: <Layout />,
    children: [
      { index: true, element: <Overview /> },
      { path: 'jobs', element: <Jobs /> },
      { path: 'targets', element: <Targets /> },
      { path: 'companies', element: <Companies /> },
      { path: 'skills', element: <Skills /> },
      { path: 'history', element: <History /> },
      { path: 'runs', element: <Runs /> },
      { path: 'setup', element: <Setup /> },
      { path: 'settings/:section?', element: <Settings /> },
      { path: '*', element: <div className="empty">Page not found.</div> },
    ],
  },
])

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  </StrictMode>,
)
