# Agentic Invoice Assistant

An intelligent invoice processing system powered by LangGraph workflows and AI agents. This application automates invoice extraction, contract matching, and approval workflows using LLM-based agents.

## Features

- **AI-Powered Invoice Extraction**: Automatically extract invoice details using LLM and OCR
- **Contract Matching**: Match invoices against existing contracts for validation
- **Intelligent Chat Interface**: Natural language queries about invoices
- **Approval Workflows**: Automated routing based on invoice amounts and business rules
- **Premium UI**: Modern, responsive interface built with React and Tailwind CSS

## Tech Stack

### Backend
- Python with FastAPI
- LangGraph for workflow orchestration
- PostgreSQL for data persistence
- Redis for caching and queuing
- MinIO for document storage
- OpenAI GPT models for LLM capabilities

### Frontend
- React with TypeScript
- Vite for build tooling
- Tailwind CSS for styling
- React Router for navigation

## Project Structure

```
.
├── backend/          # FastAPI backend application
│   ├── app/         # Main application code
│   ├── requirements.txt
│   └── ...
├── frontend/        # React frontend application
│   ├── src/
│   ├── package.json
│   └── ...
├── ops/             # Docker and deployment configurations
│   ├── docker-compose.yml
│   ├── .env.example
│   └── ...
├── tests/           # Test suites
└── Makefile         # Common development commands
```

## Getting Started

### Prerequisites
- Docker and Docker Compose
- Python 3.10+
- Node.js 18+
- OpenAI API key

### Setup

1. Clone the repository:
```bash
git clone https://github.com/apolisapps/agentic-invoice-assistant.git
cd agentic-invoice-assistant
```

2. Copy environment file and configure:
```bash
cp ops/.env.example ops/.env
# Edit ops/.env with your API keys and configuration
```

3. Start the services:
```bash
make up
```

4. Access the application:
- Frontend: http://localhost:5173
- Backend API: http://localhost:8000
- API Documentation: http://localhost:8000/docs

## Development

### Backend Development
```bash
cd backend
pip install -r requirements.txt
python -m app.main
```

### Frontend Development
```bash
cd frontend
npm install
npm run dev
```

## License

Copyright © 2024 Apolis Apps

## Contributing

Please read our contributing guidelines before submitting pull requests.
