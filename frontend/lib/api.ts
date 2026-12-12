export const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
export type Profile = {id?: string; user_id?: string; degree_level: string|null; university: string|null; major: string|null; academic_year: string|null; nationality: string|null; gpa: number|null; gpa_scale: number|null; languages: Record<string,string>; skills: string[]; interests: string[]; preferred_opportunity_types: string[]; preferred_locations: string[]; remote_preference: boolean|null; extra_data: Record<string,unknown>};
export type Opportunity = {id:string; title:string; organization:string; description:string; opportunity_type:string|null; source:string; source_url:string; location:string|null; remote:boolean|null; deadline:string|null; published_at:string|null; discovered_at:string; funding_status:string|null; degree_requirements:string[]|null; major_requirements:string[]|null; nationality_restrictions:string[]|null; minimum_gpa:number|null; language_requirements:Record<string,string>|null; required_skills:string[]|null; preferred_skills:string[]|null; fields:string[]|null; keywords:string[]|null; active:boolean; saved:boolean};
export type Recommendation = {opportunity: Opportunity; eligibility:{status:"eligible"|"ineligible"|"uncertain";passed:string[];failed:string[];unknown:string[]}; match:{overall_score:number;components:{name:string;score:number;weight:number;explanation:string}[];matched_characteristics:string[];missing_preferred_characteristics:string[];explanation:string}};

/** An API failure that keeps the HTTP status, so pages can tell "no profile yet" (409) from other errors. */
export class ApiError extends Error {
  constructor(message: string, public status: number) { super(message); }
}

export function token() { return typeof window === "undefined" ? null : localStorage.getItem("token"); }

export async function api<T>(path:string, options:RequestInit = {}):Promise<T> {
  const auth = token(); const headers = new Headers(options.headers); headers.set("Content-Type", "application/json"); if(auth) headers.set("Authorization", `Bearer ${auth}`);
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, {...options, headers, cache:"no-store"});
  } catch {
    throw new ApiError(`Cannot reach the OpportunityMatch server at ${API_URL}. Check that the backend is running.`, 0);
  }
  if(response.status === 401 && auth && !path.startsWith("/api/auth/")) {
    // The saved login expired or is no longer valid: clear it and send the user back to log in.
    localStorage.removeItem("token");
    window.location.assign("/login");
    throw new ApiError("Your session has expired. Please log in again.", 401);
  }
  if(!response.ok) { let detail = response.statusText; try { const body = await response.json(); detail = typeof body.detail === "string" ? body.detail : detail; } catch {} throw new ApiError(detail, response.status); }
  return response.status === 204 ? undefined as T : response.json();
}

export function errorMessage(error: unknown, fallback = "Something went wrong.") { return error instanceof Error ? error.message : fallback; }
export function requireAuth(router:{replace:(path:string)=>void}) { if(!token()) router.replace("/login"); }
