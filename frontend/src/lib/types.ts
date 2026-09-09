export type ClientStatus = 'new' | 'contacted' | 'booked' | 'repeat' | 'lost'
export type Difficulty = 'easy' | 'moderate' | 'hard'
export type TourStatus = 'draft' | 'open' | 'full' | 'completed' | 'cancelled'
export type PaymentStatus = 'unpaid' | 'deposit' | 'paid'
export type Segment = 'all' | 'past_clients' | 'never_booked' | 'tour_attendees'
export type Language = 'en' | 'ru' | 'uz'
export type ReceiptStatus = 'pending' | 'approved' | 'rejected'
export type RewardStatus = 'pending' | 'earned' | 'used' | 'void'
export type TransactionType = 'income' | 'expense'
export type AdminRole = 'owner' | 'staff'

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
  destination_id: number | null
  destination_name: string | null
  meeting_point_id: number | null
  meeting_point: string | null
  what_to_bring: string | null
  created_at: string
  booked: number
  spots_left: number
  /** What the bot shows: the saved point, or the free-text fallback. */
  resolved_meeting_point: string | null
  resolved_route_description: string | null
  resolved_what_to_bring: string | null
  route_inherited: boolean
  bring_inherited: boolean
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
  price_due: string
  deposit_due: string
  balance_due: string
  discount_percent: string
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
  bot_blocked: boolean
  bot_blocked_at: string | null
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
  price: string
  discount_percent: string
  price_due: string
  balance_due: string
  tour_status: TourStatus | null
}

export interface ClientStats {
  ltv: string
  bookings: number
  tours_completed: number
  outstanding: string
  first_booking_at: string | null
  last_booking_at: string | null
  avg_order: string
}

export interface InvitedClient {
  id: number
  name: string | null
  status: ClientStatus
  joined_at: string
  bookings: number
  travelled: boolean
}

export interface ReferralReward {
  id: number
  referrer_id: number
  referrer_name: string | null
  invitee_id: number
  invitee_name: string | null
  tour_name: string | null
  percent: string
  status: RewardStatus
  earned_at: string | null
  created_at: string
}

export interface ClientReferralInfo {
  code: string | null
  link: string | null
  invited_by_id: number | null
  invited_by_name: string | null
  invited: InvitedClient[]
  available_percent: string
  rewards: ReferralReward[]
}

export interface ClientDetail {
  client: Client
  bookings: ClientBooking[]
  interactions: Interaction[]
  stats: ClientStats
  referral: ClientReferralInfo
  receipts: Receipt[]
}

export interface SourceStat {
  source: string
  leads: number
  bookings: number
  conversion: number
  revenue: string
}

export interface ActionItem {
  kind: string
  label: string
  count: number
  href: string
}

export interface MonthTotal {
  month: string
  income: string
  expenses: string
  net: string
}

export interface Dashboard {
  revenue_this_month: string
  revenue_last_month: string
  revenue_change: number
  expenses_this_month: string
  net_this_month: string
  outstanding: string
  outstanding_bookings: number
  total_leads: number
  leads_this_week: number
  bookings_this_month: number
  conversion_rate: number
  repeat_rate: number
  actions: ActionItem[]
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
  by_month: MonthTotal[]
  revenue: string
}

export interface BroadcastPreview {
  segment: Segment
  recipients: number
  message: string
  variants: Record<string, string> | null
  by_language: Record<string, number>
  blocked: number
}

export interface BroadcastResult {
  broadcast_id: number
  recipients: number
  delivered: number
  failed: number
  blocked: number
}

export interface BroadcastLog {
  id: number
  segment: Segment
  tour_id: number | null
  message: string
  message_ru: string | null
  message_uz: string | null
  recipients: number
  delivered: number
  failed: number
  blocked: number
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

export interface Transaction {
  id: number
  type: TransactionType
  category: string
  amount: string
  currency: string
  occurred_on: string
  description: string | null
  tour_id: number | null
  client_id: number | null
  booking_id: number | null
  receipt_id: number | null
  created_by: string | null
  created_at: string
  tour_name: string | null
  client_name: string | null
}

export interface CategoryTotal {
  type: string
  category: string
  total: string
  entries: number
}

export interface TourProfit {
  tour_id: number
  name: string
  start_date: string
  status: string
  currency: string
  booked: number
  income: string
  expenses: string
  net: string
}

export interface ProfitAndLoss {
  income: string
  expenses: string
  net: string
  margin: number
  entries: number
  outstanding: string
  outstanding_bookings: number
  by_category: CategoryTotal[]
  by_month: MonthTotal[]
  by_tour: TourProfit[]
}

export interface ReferrerStat {
  client_id: number
  name: string | null
  invited: number
  travelled: number
  revenue_from_invitees: string
}

export interface AppSettings {
  referral_discount_percent: string
  deposit_percent: string
}

export interface Administrator {
  id: number
  email: string
  full_name: string | null
  role: AdminRole
  is_active: boolean
  last_login_at: string | null
  created_at: string
}

export interface Destination {
  id: number
  name: string
  name_ru: string | null
  name_uz: string | null
  region: string | null
  summary: string | null
  summary_ru: string | null
  summary_uz: string | null
  route_description: string | null
  route_description_ru: string | null
  route_description_uz: string | null
  what_to_bring: string | null
  what_to_bring_ru: string | null
  what_to_bring_uz: string | null
  difficulty: Difficulty
  duration_days: number
  default_price: string | null
  default_capacity: number | null
  meeting_point_id: number | null
  notes: string | null
  is_active: boolean
  created_at: string
  tours_count: number
}

export interface MaintenanceScope {
  key: string
  clears: string
}

export interface MaintenanceCounts {
  [table: string]: number
}
