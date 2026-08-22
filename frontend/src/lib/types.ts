export type ClientStatus = 'new' | 'contacted' | 'booked' | 'repeat' | 'lost'
export type Difficulty = 'easy' | 'moderate' | 'hard'
export type TourStatus = 'draft' | 'open' | 'full' | 'completed' | 'cancelled'
export type PaymentStatus = 'unpaid' | 'deposit' | 'paid'
export type Segment = 'all' | 'past_clients' | 'never_booked' | 'tour_attendees'
export type Language = 'en' | 'ru' | 'uz'
export type ReceiptStatus = 'pending' | 'approved' | 'rejected'

export interface Tour {
  id: number
  name: string
  route_description: string | null
  start_date: string
  end_date: string | null
  capacity: number
  price: string
  currency: string
  difficulty: Difficulty
  status: TourStatus
  meeting_point_id: number | null
  meeting_point: string | null
  what_to_bring: string | null
  created_at: string
  booked: number
  spots_left: number
  /** What the bot shows: the saved point, or the free-text fallback. */
  resolved_meeting_point: string | null
}

export interface MeetingPoint {
  id: number
  name: string
  address: string
  notes: string | null
  is_active: boolean
  created_at: string
  tours_count: number
}

export interface RosterEntry {
  booking_id: number
  client_id: number
  full_name: string | null
  phone: string | null
  username: string | null
  payment_status: PaymentStatus
  amount_paid: string
  registered_at: string
}

export interface Client {
  id: number
  telegram_id: number
  full_name: string | null
  phone: string | null
  username: string | null
  source: string | null
  status: ClientStatus
  language: Language
  first_contact_at: string
  last_activity_at: string
  notes: string | null
  bookings_count: number
}

export interface Interaction {
  id: number
  type: 'message' | 'booking' | 'status_change' | 'admin_note'
  content: string | null
  created_at: string
}

export interface ClientBooking {
  booking_id: number
  tour_id: number
  tour_name: string
  start_date: string
  payment_status: PaymentStatus
  amount_paid: string
  registered_at: string
}

export interface ClientDetail {
  client: Client
  bookings: ClientBooking[]
  interactions: Interaction[]
}

export interface SourceStat {
  source: string
  leads: number
  bookings: number
  conversion: number
  revenue: string
}

export interface Dashboard {
  total_leads: number
  leads_this_week: number
  bookings_this_month: number
  revenue: string
  conversion_rate: number
  leads_by_source: SourceStat[]
  upcoming_tours: {
    id: number
    name: string
    start_date: string
    capacity: number
    booked: number
    spots_left: number
    status: TourStatus
  }[]
}

export interface BroadcastPreview {
  segment: Segment
  recipients: number
  message: string
  /** Per-language renderings; null when one text goes to everyone. */
  variants: Record<string, string> | null
}

export interface BroadcastResult {
  broadcast_id: number
  recipients: number
  delivered: number
  failed: number
}

export interface BroadcastLog {
  id: number
  segment: Segment
  tour_id: number | null
  message: string
  recipients: number
  delivered: number
  failed: number
  created_at: string
}

export interface TrackingLink {
  id: number
  label: string
  note: string | null
  created_at: string
  url: string
  leads: number
  bookings: number
}

export interface TourImage {
  id: number
  tour_id: number
  content_type: string
  filename: string | null
  byte_size: number
  sort_order: number
  created_at: string
  url: string
}

export interface Receipt {
  id: number
  booking_id: number
  client_id: number
  client_name: string | null
  client_phone: string | null
  tour_id: number
  tour_name: string
  tour_price: string
  currency: string
  payment_status: PaymentStatus
  amount_paid: string
  status: ReceiptStatus
  amount: string | null
  caption: string | null
  review_note: string | null
  reviewed_by: string | null
  reviewed_at: string | null
  created_at: string
  photo_url: string
}
