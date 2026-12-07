export type CostRecord = {
  reference_no: string; usage_start: string; usage_end: string; service: string;
  region: string | null; compartment_id: string | null; compartment_name: string | null;
  resource_id: string | null; currency: string; amount: string;
};
export type Filters = { date_from: string; date_to: string; service: string; region: string;
  compartment: string; currency: string; q: string; page: number; page_size: number };
export type Dashboard = {
  status: 'available' | 'no_data' | 'no_matches';
  metadata: null | { kind: 'synthetic' | 'observed' | 'partial'; source_id: string;
    profile: string; version: string; updated_at: string; date_min: string; date_max: string;
    selected_currency: string; coverage: string; complete_through: null;
    source_type?: string; precision_scale?: number; fact_grain?: string;
    connection?: { home_region: string; checked_at?: string; subscribed_regions: { region: string; home: boolean; status: string }[];
      iam_compartment_count: number | null; operations: { operation: string; region: string; status: string; http_status?: number | null; code?: string }[] } | null };
  options: null | { services: string[]; regions: (string | null)[]; currencies: string[];
    compartments: { id: string | null; name: string | null }[] };
  summary: null | { rows: number; total: string | null; service_count: number;
    region_count: number; compartment_count: number; days_with_records: number };
  daily: { date: string; amount: string; rows: number }[];
  services: { service: string; amount: string; rows: number }[];
  records: CostRecord[];
  pagination: { page: number; page_size: number; total: number | null; pages: number };
};
