// One route per leg, but the server's state decides which slide is open.
import { Navigate, useParams } from 'react-router-dom'
import Deck from '../../components/deck/Deck'
import { Loading } from '../../components/States'
import { useData } from '../../lib/live'
import type { Session } from '../../lib/types'
import Result from './Result'

export default function Leg() {
  const { id = '' } = useParams()
  const { data, error } = useData<Session>(`/student/${id}/session`)
  if (!data) return <Loading error={error} />
  if (data.slide && data.state !== 'done') return <Deck session={data} studentId={id} />
  if (data.state === 'done' && data.result) return <Result session={data} studentId={id} />
  return <Navigate to={`/student/${id}`} replace />
}
