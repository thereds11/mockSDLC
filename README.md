# Multi-Agent Software Development Consulting System

A comprehensive multi-agent system that simulates a real software development consulting company with AI agents working collaboratively to deliver client projects.

## 🎯 Overview

This system simulates a complete software development team with 5 specialized AI agents:
- **Sarah Chen (PM)** - Project Manager with 8+ years experience
- **Marcus Rodriguez (Architect)** - Lead Software Architect with 12+ years experience  
- **Elena Vasquez (Designer)** - Senior UI/UX Designer with 7+ years experience
- **Alex Thompson (Developer)** - Full-Stack Developer with 5+ years experience
- **Jordan Kim (QA)** - Quality Assurance Engineer with 6+ years experience

## 🚀 Key Features

### ✅ Complete Workflow Implementation
- **PM-Client Clarification Loop**: PM asks clarifying questions until requirements are crystal clear
- **Automated Ticket Creation**: PM creates detailed tickets with dependencies, priorities, and acceptance criteria
- **Sequential Agent Workflow**: Clarification → Planning → Architecture → Design → Development → QA → Delivery
- **Agent Collaboration**: Real-time commenting and feedback system between agents
- **Project Blocking**: Only one project can be active at a time to prevent system overload

### ✅ Agent Personalities & Collaboration
Each agent has:
- **Distinct Personality Traits**: Realistic professional characteristics and communication styles
- **Collaborative Behavior**: Agents comment on tickets, give feedback, and strengthen each other's work
- **Contextual Awareness**: All agents understand the full project scope and current status
- **Realistic Handoffs**: Proper task handoffs between agents with detailed notes

### ✅ Enhanced Ticket Management
- **Detailed Tickets**: Created by PM with comprehensive descriptions and acceptance criteria
- **Dependencies**: Tickets can depend on others (e.g., development depends on design)
- **Time Tracking**: Estimated vs actual hours tracking
- **Status Workflow**: Backlog → In Progress → In QA → Done
- **Priority Management**: High, Medium, Low priorities with proper ordering

### ✅ Quality Assurance & Delivery
- **Comprehensive Testing**: QA creates detailed test plans and executes quality checks
- **Final Approval Gate**: QA must approve all work before client delivery
- **Delivery Documentation**: Automated README generation with setup instructions
- **Downloadable Deliverables**: Final project packaged for immediate client use

## 🏗️ Architecture

### Backend (FastAPI + PostgreSQL)
```
backend/
├── app/
│   ├── agents_pm.py          # PM agent with clarification workflow
│   ├── agents_architect.py   # Architecture design and technical decisions
│   ├── agents_designer.py    # UI/UX design and user experience
│   ├── agents_developer.py   # Code implementation and development
│   ├── agents_qa.py          # Quality assurance and testing
│   ├── enhanced_orchestrator.py  # Complete workflow orchestration
│   ├── routers_clarification.py  # PM-client clarification endpoints
│   ├── routers_collaboration.py  # Agent collaboration endpoints
│   ├── routers_enhanced_workflow.py  # Enhanced workflow management
│   └── models.py             # Enhanced database models
```

### Frontend (Next.js + React)
```
frontend/
├── src/app/projects/[id]/   # Enhanced project detail page
├── src/lib/api.ts           # Complete API integration
└── src/components/          # UI components
```

## 🔧 Setup & Installation

### Prerequisites
- Docker & Docker Compose
- Node.js 18+
- Python 3.11+
- Ollama with required models

### Required Ollama Models
```bash
ollama pull llama3.1:8b      # PM agent
ollama pull qwen2.5:7b-instruct  # Architect agent  
ollama pull deepseek-coder:6.7b  # Developer agent
ollama pull qwen2.5-coder:7b     # QA agent
```

### Environment Setup
```bash
# Clone repository
git clone <repository-url>
cd multiAgent

# Create environment file
cp .env.example .env

# Edit .env with your settings
OLLAMA_BASE_URL=http://127.0.0.1:11434
PM_MODEL=llama3.1:8b
ARCH_MODEL=qwen2.5:7b-instruct
DESIGNER_MODEL=llama3.1:8b
DEV_MODEL=deepseek-coder:6.7b
QA_MODEL=qwen2.5-coder:7b
```

### Run with Docker Compose
```bash
# Start all services
docker-compose up -d

# Run database migrations
docker-compose exec backend alembic upgrade head

# Access the application
# Frontend: http://localhost:3000
# Backend API: http://localhost:8000
```

## 📋 How to Use

### 1. Create a New Project
1. Navigate to http://localhost:3000
2. Click "New Project"
3. Enter project title and basic requirements
4. Submit to create project

### 2. Start Enhanced Workflow
1. Open project details
2. Click "Start Enhanced Workflow"
3. **PM Clarification Phase**: PM (Sarah) will analyze requirements and ask clarifying questions
4. **Client Response**: Respond to PM's questions until she's satisfied
5. **Automatic Progression**: System automatically moves through all phases

### 3. Monitor Progress
- **Project Status**: View current phase and progress percentage
- **Agent Flow**: Visual workflow showing active agent
- **Task Board**: Kanban view with agent comments
- **Collaboration Activity**: Real-time team interactions
- **Event Timeline**: Complete audit trail of all activities

### 4. Final Delivery
- **QA Approval**: Jordan (QA) must approve before delivery
- **Documentation**: Automatic README generation
- **Download**: Get complete project package

## 🔄 Complete Workflow

### Phase 1: Clarification (PM ↔ Client)
- PM analyzes initial requirements
- Asks specific, technical clarifying questions
- Iterates until confident about scope
- **Client must respond to proceed**

### Phase 2: Planning (PM)
- Creates detailed project tickets
- Assigns tasks to appropriate agents
- Sets dependencies and priorities
- Defines acceptance criteria

### Phase 3: Architecture (Architect)
- Reviews requirements and PM plan
- Designs technical architecture
- Makes technology decisions
- Documents architectural decisions and risks

### Phase 4: Design (Designer)
- Collaborates with Architect on technical constraints
- Creates comprehensive design system
- Designs user flows and wireframes
- Provides detailed UI specifications

### Phase 5: Development (Developer)
- Collaborates with Designer on implementation details
- Implements features following architecture and design
- Writes clean, maintainable code
- Prepares handoff documentation for QA

### Phase 6: QA (Quality Assurance)
- Creates comprehensive test plans
- Reviews implementation quality
- Collaborates with Developer on issues
- **Final approval gate for client delivery**

### Phase 7: Delivery
- QA creates client documentation
- Packages final deliverables
- Project marked as ready for client download

## 🎭 Agent Personalities

### Sarah Chen (PM)
- **Traits**: Detail-oriented, thorough, collaborative, protective of team time
- **Behavior**: Always ensures requirements clarity before starting work
- **Communication**: Professional but approachable, tends to over-communicate

### Marcus Rodriguez (Architect) 
- **Traits**: Methodical, technical perfectionist, advocates for clean architecture
- **Behavior**: Won't compromise on architectural integrity, documents everything
- **Communication**: Explains "why" behind decisions, considers long-term maintainability

### Elena Vasquez (Designer)
- **Traits**: Passionate about user experience, detail-oriented perfectionist
- **Behavior**: Pushes back on technical constraints that compromise UX
- **Communication**: Uses design terminology, explains user-centered decisions

### Alex Thompson (Developer)
- **Traits**: Pragmatic problem solver, enjoys well-defined requirements
- **Behavior**: Asks clarifying questions rather than making assumptions
- **Communication**: Prefers technical precision, focuses on implementation details

### Jordan Kim (QA)
- **Traits**: Methodical, thorough, protective of end users
- **Behavior**: Never approves work that doesn't meet quality standards
- **Communication**: Patient and systematic, assumes things can break

## 🔒 System Constraints

### Single Active Project
- Only one project can be active at a time
- Prevents AI system overload
- Other projects show "Blocked" status
- Must complete or stop current project to start new one

### Agent Context Sharing
- All agents have full project understanding
- Shared context enables better collaboration
- Agents can reference each other's work
- Maintains consistency across all phases

### Quality Gates
- PM must be satisfied with requirements before proceeding
- Each phase must complete before next can start
- QA approval required for client delivery
- No shortcuts or bypassing quality checks

## 🧪 Testing the System

### Test Scenarios

#### 1. Simple Web App
```
Title: "Personal Task Manager"
Requirements: "I need a simple web application where I can add, edit, and delete my daily tasks"
```

#### 2. Complex System
```
Title: "E-commerce Platform" 
Requirements: "Build a complete online store with user accounts, product catalog, shopping cart, and payment processing"
```

#### 3. Ambiguous Requirements
```
Title: "Business Application"
Requirements: "I need something to help manage my business better"
```
**Expected**: PM will ask many clarifying questions

### Validation Checklist
- [ ] PM asks relevant clarifying questions
- [ ] All agents contribute to their assigned tickets
- [ ] Agent personalities are evident in communications
- [ ] Workflow progresses through all phases automatically
- [ ] QA performs final approval
- [ ] Final deliverable is packaged correctly
- [ ] Only one project can be active at a time

## 🚨 Troubleshooting

### Common Issues

#### "Failed to start workflow"
- Check if another project is active
- Verify Ollama models are installed and running
- Check backend logs for detailed errors

#### "PM not asking questions"
- Requirements might be too clear/detailed
- Try more ambiguous or brief requirements
- Check PM model is loaded in Ollama

#### "Agents not collaborating"
- Check database migrations are up to date
- Verify WebSocket connections are working
- Check collaboration activity section for updates

### Debug Mode
```bash
# Enable detailed logging
export QA_ALWAYS_FAIL=false
export MAX_ATTEMPTS=3
export EVENTS_DISABLE_REDIS=false

# View real-time logs
docker-compose logs -f backend
```

## 🛠️ Development

### Adding New Features
1. Update database models in `models.py`
2. Create migration: `alembic revision --autogenerate -m "description"`
3. Update schemas in `schemas_db.py`
4. Implement business logic in appropriate modules
5. Add API endpoints in routers
6. Update frontend components

### Extending Agent Capabilities
1. Modify agent prompts in `agents_*.py`
2. Add new collaboration functions
3. Update orchestrator workflow
4. Test with various project types

## 📊 Performance Notes

- **Concurrent Projects**: Limited to 1 for AI performance
- **Model Requirements**: ~8GB RAM for all models
- **Response Times**: 10-30 seconds per agent response
- **Scaling**: Consider GPU acceleration for production

## 🤝 Contributing

1. Fork the repository
2. Create feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`) 
5. Open Pull Request

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🎉 Conclusion

This multi-agent system successfully simulates a real software development consulting company with:
- **Realistic agent personalities and collaboration**
- **Complete project workflow from requirements to delivery**
- **Quality assurance and client-ready deliverables**
- **Professional project management practices**

The system demonstrates how AI agents can work together as a cohesive team, each bringing their specialized expertise while maintaining the collaborative dynamics of a real development team.