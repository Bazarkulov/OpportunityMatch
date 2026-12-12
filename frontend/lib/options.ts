// Values the backend recognizes (backend/eligibility.py and backend/normalization.py).
export const DEGREES = ["Bachelor's", "Master's", "Doctoral"];

export const MAJORS = [
  "Computer Science", "Data Science", "Engineering", "Robotics", "Economics", "Finance", "Design",
  "Public Policy", "Environmental Science", "Biology", "Chemistry", "Physics", "Mathematics",
];

export const LANGUAGE_LEVELS = ["Basic", "Conversational", "Professional Fluency", "Native"];

export const OPPORTUNITY_TYPES = [
  "Internship", "Research Internship", "Research", "Fellowship", "Scholarship", "Exchange Program", "Co-op", "Graduate Program",
];

export const COUNTRIES = [
  "Afghanistan", "Albania", "Algeria", "Andorra", "Angola", "Antigua and Barbuda", "Argentina", "Armenia", "Australia", "Austria",
  "Azerbaijan", "Bahamas", "Bahrain", "Bangladesh", "Barbados", "Belarus", "Belgium", "Belize", "Benin", "Bhutan", "Bolivia",
  "Bosnia and Herzegovina", "Botswana", "Brazil", "Brunei", "Bulgaria", "Burkina Faso", "Burundi", "Cabo Verde", "Cambodia",
  "Cameroon", "Canada", "Central African Republic", "Chad", "Chile", "China", "Colombia", "Comoros", "Congo",
  "Costa Rica", "Côte d'Ivoire", "Croatia", "Cuba", "Cyprus", "Czechia", "Democratic Republic of the Congo", "Denmark", "Djibouti",
  "Dominica", "Dominican Republic", "Ecuador", "Egypt", "El Salvador", "Equatorial Guinea", "Eritrea", "Estonia", "Eswatini",
  "Ethiopia", "Fiji", "Finland", "France", "Gabon", "Gambia", "Georgia", "Germany", "Ghana", "Greece", "Grenada", "Guatemala",
  "Guinea", "Guinea-Bissau", "Guyana", "Haiti", "Honduras", "Hungary", "Iceland", "India", "Indonesia", "Iran", "Iraq", "Ireland",
  "Israel", "Italy", "Jamaica", "Japan", "Jordan", "Kazakhstan", "Kenya", "Kiribati", "Kuwait", "Kyrgyzstan", "Laos", "Latvia",
  "Lebanon", "Lesotho", "Liberia", "Libya", "Liechtenstein", "Lithuania", "Luxembourg", "Madagascar", "Malawi", "Malaysia",
  "Maldives", "Mali", "Malta", "Marshall Islands", "Mauritania", "Mauritius", "Mexico", "Micronesia", "Moldova", "Monaco",
  "Mongolia", "Montenegro", "Morocco", "Mozambique", "Myanmar", "Namibia", "Nauru", "Nepal", "Netherlands", "New Zealand",
  "Nicaragua", "Niger", "Nigeria", "North Korea", "North Macedonia", "Norway", "Oman", "Pakistan", "Palau", "Palestine", "Panama",
  "Papua New Guinea", "Paraguay", "Peru", "Philippines", "Poland", "Portugal", "Qatar", "Romania", "Russia", "Rwanda",
  "Saint Kitts and Nevis", "Saint Lucia", "Saint Vincent and the Grenadines", "Samoa", "San Marino", "Sao Tome and Principe",
  "Saudi Arabia", "Senegal", "Serbia", "Seychelles", "Sierra Leone", "Singapore", "Slovakia", "Slovenia", "Solomon Islands",
  "Somalia", "South Africa", "South Korea", "South Sudan", "Spain", "Sri Lanka", "Sudan", "Suriname", "Sweden", "Switzerland",
  "Syria", "Taiwan", "Tajikistan", "Tanzania", "Thailand", "Timor-Leste", "Togo", "Tonga", "Trinidad and Tobago", "Tunisia",
  "Turkey", "Turkmenistan", "Tuvalu", "Uganda", "Ukraine", "United Arab Emirates", "United Kingdom", "United States", "Uruguay",
  "Uzbekistan", "Vanuatu", "Vatican City", "Venezuela", "Vietnam", "Yemen", "Zambia", "Zimbabwe",
];

// Suggestions on the profile page. Students can type anything else; these are the terms the matching
// recognizes best (backend/normalization.py SKILLS and FIELDS, backend/matching.py SYNONYMS).
export const SKILL_SUGGESTIONS = [
  "Python", "SQL", "JavaScript", "TypeScript", "React", "Java", "C++", "Machine Learning", "Computer Vision",
  "Data Analysis", "Cloud Computing", "Git", "Figma", "ROS2", "Research", "Writing",
];

export const INTEREST_SUGGESTIONS = [
  "Artificial Intelligence", "Data Science", "Software Engineering", "Robotics", "Finance", "Design",
  "Climate", "Public Policy", "Healthcare", "Education", "Entrepreneurship", "Research",
];

export const LOCATION_SUGGESTIONS = ["Remote", "Seoul", "Singapore", "Tokyo", "Berlin", "London", "New York", "San Francisco"];

export const LANGUAGE_SUGGESTIONS = [
  "English", "Korean", "Russian", "Chinese", "Japanese", "German", "French", "Spanish", "Kazakh", "Uzbek", "Kyrgyz",
];

export const ACADEMIC_YEARS = ["First year", "Second year", "Third year", "Fourth year", "Final year", "Graduate"];
