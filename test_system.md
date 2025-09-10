# System Validation Test Script

This document provides step-by-step test scenarios to validate the enhanced multi-agent system is working correctly.

## Pre-Test Setup

### 1. Verify System is Running
```bash
# Check all services are up
docker-compose ps

# Expected: All services should be "Up"
# - backend
# - frontend  
# - postgres
# - redis
```

### 2. Verify Ollama Models
```bash
# Check required models are installed
ollama list

# Expected models:
# - llama3.1:8b (PM)
# - qwen2.5:7b-instruct (Architect)  
# - deepseek-coder:6.7b (Developer)
# - qwen2.5-coder:7b (QA)
```

### 3. Access Application
- Frontend: http://localhost:3000
- Backend API: http://localhost:8000/docs

## Test Scenario 1: Simple Project with Clear Requirements

### Step 1: Create Project
1. Navigate to http://localhost:3000
2. Click "New Project"
3. Fill in:
   - **Title**: "Simple Todo App"
   - **Requirements**: "Create a web-based todo application where users can add, edit, delete, and mark tasks as complete. Include a clean, modern interface with drag-and-drop functionality."
4. Click "Create"

### Step 2: Verify Project Creation
- ✅ Project appears in projects list
- ✅ Project detail page loads
- ✅ Project status shows "New"
- ✅ No workflow status card visible yet

### Step 3: Start Enhanced Workflow
1. Click "Start Enhanced Workflow" 
2. **Expected Results**:
   - ✅ Workflow status card appears
   - ✅ Current phase shows "clarification"
   - ✅ Agent flow visualization shows PM as active
   - ✅ Project marked as "Active"

### Step 4: PM Clarification (May Skip for Clear Requirements)
**If PM is satisfied with clear requirements:**
- ✅ Phase automatically progresses to "planning"
- ✅ No clarification messages appear
- ✅ Tasks start appearing in Kanban board

**If PM asks questions:**
- ✅ PM-Client Discussion section appears
- ✅ PM message with questions
- ✅ Client response box available
- ✅ After responding, workflow progresses

### Step 5: Automatic Workflow Progression
Watch the system automatically progress through phases:

1. **Planning Phase** (2-5 minutes)
   - ✅ Current phase: "planning"
   - ✅ Tasks appear in Kanban board
   - ✅ Each task assigned to different agents
   - ✅ PM comments on tickets explaining requirements

2. **Architecture Phase** (3-7 minutes)
   - ✅ Current phase: "architecture"
   - ✅ Architecture tasks move to "In Progress" then "Done"
   - ✅ Marcus (Architect) comments on tickets

3. **Design Phase** (3-7 minutes)
   - ✅ Current phase: "design"
   - ✅ Design tasks progress through workflow
   - ✅ Elena (Designer) comments on tickets
   - ✅ Designer may collaborate with Architect

4. **Development Phase** (5-10 minutes)
   - ✅ Current phase: "development"
   - ✅ Development tasks progress
   - ✅ Alex (Developer) comments on implementation
   - ✅ Developer may collaborate with Designer

5. **QA Phase** (3-7 minutes)
   - ✅ Current phase: "qa"
   - ✅ Tasks move to "In QA" status
   - ✅ Jordan (QA) reviews and approves work
   - ✅ QA creates test plans and provides feedback

6. **Delivery Phase** (1-2 minutes)
   - ✅ Current phase: "delivery"
   - ✅ All tasks marked "Done"
   - ✅ Project status: "Ready for Delivery"
   - ✅ Download options available

### Step 6: Validate Final Deliverables
- ✅ Progress shows 100%
- ✅ "Ready for Delivery" badge visible
- ✅ "Prepare Delivery" button works
- ✅ Final project download available
- ✅ Delivery documentation generated

## Test Scenario 2: Ambiguous Requirements (PM Clarification)

### Step 1: Create Vague Project
1. Create new project:
   - **Title**: "Business Management System"
   - **Requirements**: "I need something to help manage my business operations better"

### Step 2: Start Workflow and Expect Clarification
1. Start Enhanced Workflow
2. **Expected PM Behavior**:
   - ✅ Phase stays in "clarification"
   - ✅ PM-Client Discussion appears
   - ✅ Sarah (PM) asks specific questions about:
     - Business type and size
     - Specific operations to manage
     - User roles and permissions
     - Technical requirements
     - Integration needs

### Step 3: Respond to PM Questions
1. Provide detailed answers to PM's questions
2. **Expected**:
   - ✅ PM asks follow-up questions if needed
   - ✅ Eventually PM is satisfied and workflow progresses
   - ✅ More detailed tickets created based on clarification

## Test Scenario 3: System Constraints Validation

### Step 1: Test Single Active Project Limit
1. With one project active, try to start another
2. **Expected**:
   - ✅ Other projects show "Blocked" status
   - ✅ "Start Enhanced Workflow" button disabled
   - ✅ Error message about active project limit

### Step 2: Test Emergency Stop
1. On active project, click "Emergency Stop"
2. **Expected**:
   - ✅ Workflow stops immediately
   - ✅ Project no longer marked as active
   - ✅ Other projects can now start
   - ✅ Progress preserved at current state

## Test Scenario 4: Agent Collaboration Validation

### Step 1: Monitor Team Collaboration
During any active project:
1. Check "Team Collaboration" section
2. **Expected**:
   - ✅ Real-time updates as agents work
   - ✅ Different agent names (Sarah, Marcus, Elena, Alex, Jordan)
   - ✅ Meaningful collaboration messages

### Step 2: Check Task Comments
1. Click 💬 on any active task
2. **Expected**:
   - ✅ Comments from multiple agents
   - ✅ Different comment types (work_completion, collaboration, handoff)
   - ✅ Agent personalities evident in writing style
   - ✅ Timestamps show progression

### Step 3: Verify Event Timeline
1. Check "Event Timeline" section
2. **Expected**:
   - ✅ Detailed event log of all agent activities
   - ✅ Different event types (CLARIFICATION, TASK_COMPLETE, etc.)
   - ✅ Payload data shows meaningful information
   - ✅ Real-time updates during workflow

## Performance and Error Testing

### Test 1: System Load
1. Start workflow with complex requirements
2. **Monitor**:
   - CPU usage should be manageable
   - Memory usage stable
   - Response times 10-30 seconds per agent
   - No memory leaks over time

### Test 2: Error Recovery
1. Stop Ollama service during active workflow
2. **Expected**:
   - Graceful error messages
   - System doesn't crash
   - Can recover when service restored

### Test 3: Database Consistency
1. Check database after completed workflow
2. **Verify**:
   - All tasks have proper status transitions
   - Task comments are saved
   - Event timeline is complete
   - Project status correctly updated

## Success Criteria Summary

For the system to pass validation:

### ✅ Core Functionality
- [ ] Projects can be created successfully
- [ ] Enhanced workflow starts and completes
- [ ] All workflow phases execute in correct order
- [ ] Only one project can be active at a time

### ✅ Agent Behavior
- [ ] PM asks clarification questions for vague requirements
- [ ] All agents contribute to their assigned tickets
- [ ] Agent personalities are evident in communications
- [ ] Agents collaborate and provide feedback

### ✅ Workflow Management
- [ ] Tasks are created automatically by PM
- [ ] Tasks progress through proper status workflow
- [ ] Dependencies are respected
- [ ] QA approval gates work correctly

### ✅ User Experience
- [ ] Real-time updates via WebSocket
- [ ] Progress tracking works accurately
- [ ] Collaboration activity shows team interactions
- [ ] Final deliverables are properly packaged

### ✅ System Reliability
- [ ] Error handling is graceful
- [ ] Performance is acceptable
- [ ] Data consistency is maintained
- [ ] System recovery works after errors

## Troubleshooting Common Issues

### Issue: Workflow doesn't start
**Solutions**:
- Check Ollama is running and models loaded
- Verify no other project is active
- Check backend logs for errors
- Restart services if needed

### Issue: Agents not responding
**Solutions**:
- Verify model names in configuration
- Check Ollama has sufficient memory
- Monitor CPU usage and system resources
- Check agent-specific logs

### Issue: Frontend not updating
**Solutions**:
- Check WebSocket connection in browser dev tools
- Verify Redis is running for event system
- Refresh page to re-establish connection
- Check network connectivity

## Final Validation

After completing all test scenarios, the system should demonstrate:

1. **Complete workflow automation** from requirements to delivery
2. **Realistic agent collaboration** with distinct personalities
3. **Professional project management** with proper quality gates
4. **Client-ready deliverables** with documentation
5. **Robust error handling** and system constraints

This validates that the multi-agent system successfully simulates a real software development consulting company as specified in the original requirements.