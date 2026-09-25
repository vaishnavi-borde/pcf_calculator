# PCF AI Consultant - Project Overview

## What is this project?
The **PCF (Product Carbon Footprint) AI Consultant** is an enterprise-grade web application designed to help businesses calculate and analyze the carbon footprint of their products. Instead of manually filling out complex spreadsheets, users can simply chat with an AI consultant that guides them through the entire process step-by-step.

## Who is it for?
- **Sustainability Officers** who need to generate carbon footprint reports for compliance.
- **Product Managers** who want to understand the environmental impact of their supply chains.
- **General Users** who want an easy, conversational way to measure carbon emissions without needing a degree in environmental science.

## How does it work?
1. **Chat Interface**: You start by telling the AI what product you want to calculate (e.g., "I want to calculate the PCF for a cotton t-shirt").
2. **Step-by-Step Guidance**: The AI will not ask random questions. It follows a strict, logical workflow:
   - Identifies the industry.
   - Asks for the "Functional Unit" (e.g., 1 kg, 1 unit).
   - Generates a dynamic "Process Flow" (the steps to manufacture the product).
   - Asks if you have real data or need to use industry averages.
3. **Calculations**: Behind the scenes, the AI uses massive databases of emission factors to calculate the exact carbon footprint.
4. **Reports**: Finally, it generates a breakdown of the footprint, highlighting "hotspots" (the parts of the process that pollute the most).

## Key Features
- **Firebase Authentication**: Secure login system using Google or Email/Password.
- **Persistent Chat History**: All calculations are saved securely in the cloud (Firestore) and can be accessed anytime from the sidebar.
- **Strict AI Workflow**: The AI is restricted to a professional, sequential workflow to ensure high-quality calculations.
- **Enterprise Dark Mode UI**: A modern, responsive, and beautiful user interface.
