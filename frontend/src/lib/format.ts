export function money(amount: string | number, currency = 'UZS') {
  const value = typeof amount === 'string' ? Number(amount) : amount
  return `${value.toLocaleString('en-US', { maximumFractionDigits: 0 })} ${currency}`
}

export function day(iso: string) {
  return new Date(iso).toLocaleDateString('en-GB', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  })
}

export function moment(iso: string) {
  return new Date(iso).toLocaleString('en-GB', {
    day: '2-digit',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
  })
}

export const SEGMENT_LABEL: Record<string, string> = {
  all: 'All clients',
  past_clients: 'Past attendees',
  never_booked: 'Leads who never booked',
  tour_attendees: 'Attendees of a specific tour',
}

export const LANGUAGE_LABEL: Record<string, string> = {
  en: '🇬🇧 English',
  ru: '🇷🇺 Русский',
  uz: '🇺🇿 O‘zbekcha',
}

export const LANGUAGES = ['en', 'ru', 'uz'] as const
