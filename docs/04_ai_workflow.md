# The AI Workflow (State Machine)

To ensure the AI Consultant behaves professionally and doesn't hallucinate or ask random questions, the brain of this application is built using **LangGraph**. 

Instead of a single chatbot trying to do everything, the system is broken down into a **Supervisor Agent** and several **Worker Agents**.

## The State Machine Rules
The Supervisor is programmed with strict conditional logic. It looks at the current "State" (what data we have gathered so far) and decides which worker to activate next.

### Phase 1: Industry Identification (`PCF_Expert` Agent)
- **Goal**: Understand what the user wants to calculate.
- **Action**: Uses Gemini to extract the industry and generates a list of standard "Functional Units".

### Phase 2: Boundary Selection
- **Goal**: Lock in the scope of the calculation.
- **Action**: The frontend renders radio buttons. The AI halts and waits for the user to select the Functional Unit and System Boundary (e.g., Cradle-to-gate).

### Phase 3: Process Flow (`Process_Agent`)
- **Goal**: Map out how the product is made.
- **Action**: Generates a 5-step manufacturing flow (e.g., Raw Materials -> Spinning -> Knitting -> Dyeing). The user must confirm this flow.

### Phase 4: Data Collection (`Data_Collection` Agent)
- **Goal**: Gather exact numbers.
- **Action**: Asks the user if they have "Primary Data" (actual factory numbers) or if the AI should use "Secondary Data" (industry averages).

### Phase 5: Calculation (`Calculation_Agent`)
- **Goal**: Do the math.
- **Action**: Applies Emission Factors (EFs) to the data gathered in Phase 4. It also tags the data with a "Quality Flag" (e.g., A for primary data, C for AI estimates).

### Phase 6: Reporting (`Recommendation_Agent`)
- **Goal**: Deliver the results.
- **Action**: Summarizes the total carbon footprint and highlights the major hotspots for emissions reduction.
