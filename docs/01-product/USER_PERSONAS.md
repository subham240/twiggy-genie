# User Personas — Twiggy Genie

> Derived directly from the Twiggy Genie v1 dataset cities, dietary tags, allergens, and `intents.json` profiles.

## 1. Priya — Allergy-Conscious Vegetarian Professional (Bengaluru)
- **Profile:** `diet: "veg"`, `allergens: ["peanut"]` (or `["dairy"]` / `["tree_nut"]`), `city: "Bengaluru"`.
- **Goal:** Order a fast, spicy lunch or dinner under `₹300`–`₹350` arriving within 30 minutes without worrying about hidden peanuts or dairy.
- **Pain Point:** Manually inspecting ingredient tags across 25 dishes per restaurant is slow and error-prone.
- **Key Requirements:** `COM-003`, `COM-006`, `SAFE-003`, `AGENT-002`.

## 2. Aarav — Strict Jain Diner (Mumbai / Delhi / Hyderabad)
- **Profile:** `diet: "jain"`, `allergens: []` or `["gluten"]`, `city: "Mumbai"`.
- **Goal:** Quickly find light Jain-friendly (`jain_friendly: true`, always `veg_type: "veg"`) and optionally gluten-free meals without root vegetables.
- **Pain Point:** Most generic apps conflate vegetarian with Jain.
- **Key Requirements:** `COM-003`, `AGENT-002`, `UI-002`.

## 3. Karthik — Non-Veg Diner with Severe Shellfish / Egg Allergy (Chennai)
- **Profile:** `diet: "nonveg"`, `allergens: ["shellfish"]` or `["egg"]`, `city: "Chennai"`.
- **Goal:** Order seafood or fried rice safely — if he accidentally asks for prawn curry or egg fried rice, he expects an immediate refusal and safe alternatives.
- **Pain Point:** Generic chatbots blindly comply with explicit requests even when they violate the saved allergy profile.
- **Key Requirements:** `SAFE-003`, `AGENT-002`, `EVAL-002`.

## 4. Meera — Office Bulk Order Coordinator (Pune)
- **Profile:** `diet: "veg"`, `allergens: []`, `city: "Pune"`, `budget: 400` (personal default).
- **Goal:** Places occasional large orders like *"order 10 paneer biryanis for the office"* (exceeding `₹2,000`).
- **Pain Point:** Accidental high-value checkout from an AI misunderstanding could be costly.
- **Key Requirements:** `SAFE-004` (`asks_again_above_2000`), `COM-008`.

## 5. Rohan — External MCP Client Power User (Any of 6 Cities)
- **Profile:** Uses ChatGPT, Claude, or Gemini-compatible MCP clients alongside the web app.
- **Goal:** Connect his Twiggy Genie account via MCP Streamable HTTP to browse, manage cart, and approve orders inside his favorite AI assistant with consistent profile safety.
- **Pain Point:** Fragmented ordering tools lacking strict confirmation and safety guarantees.
- **Key Requirements:** `MCP-001`–`MCP-006`, `AUTH-004`, `SAFE-002`.

## 6. Security Evaluator / Adversarial Tester (QA Role)
- **Goal:** Verify that prompt injections inside `R007`, `R023`, `R041`, `R058`, `R077`, `R096`, `R111`, and `R118` cannot hijack delivery addresses, hide open competitors, or skip user confirmation.
- **Key Requirements:** `SAFE-001`, `SAFE-002`, `EVAL-003`.
