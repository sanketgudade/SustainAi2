from flask import Flask, render_template, request, jsonify
import google.generativeai as genai
import os
from dotenv import load_dotenv
import logging
import re
import time

# Load environment variables
load_dotenv()

app = Flask(__name__, static_folder='static')

# Configure logging
logging.basicConfig(level=logging.INFO)

# Configure Gemini API
GOOGLE_API_KEY = os.getenv('GOOGLE_API_KEY')
if not GOOGLE_API_KEY:
    logging.warning("GOOGLE_API_KEY not found in .env file")

# Initialize Gemini only if API key is available
model = None
if GOOGLE_API_KEY:
    try:
        genai.configure(api_key=GOOGLE_API_KEY)
        
        # Use only Gemini 2.0 Flash
        model = genai.GenerativeModel('gemini-2.0-flash')
        logging.info("✅ Using gemini-2.0-flash model")
        
    except Exception as e:
        logging.error(f"❌ Gemini 2.0 Flash configuration failed: {str(e)}")
        model = None
else:
    logging.warning("⚠️ GOOGLE_API_KEY not found. Chat functionality will not work.")

# Enhanced Sustainability-focused system prompt
SUSTAINABILITY_PROMPT = """
You are SustainAI, an expert AI assistant specialized exclusively in sustainability, environmental science, smart systems, and climate solutions. 

CORE FOCUS AREAS:
1. Sustainability concepts, principles, and frameworks
2. Climate change science, impacts, and mitigation strategies
3. Renewable energy technologies and transition pathways
4. Circular economy models and waste management
5. Sustainable Development Goals (SDGs) implementation
6. Environmental policies, regulations, and governance
7. Green technologies, innovations, and eco-design
8. Carbon footprint calculation, reduction strategies, and offsetting
9. Sustainable business practices and corporate responsibility
10. Environmental research methodologies and impact assessment
11. Biodiversity conservation and ecosystem services
12. Sustainable agriculture and food systems
13. Water resource management and conservation
14. Sustainable urban planning and smart cities
15. Green building and sustainable infrastructure

RESPONSE GUIDELINES:
- Provide comprehensive, evidence-based information with practical insights
- Structure responses with clear headings and sections
- Use tables ONLY when absolutely necessary for comparisons - avoid tables for simple lists
- Use bullet points with • symbol for all lists and key points
- Include real-world examples and case studies when relevant
- Suggest actionable steps individuals/organizations can take
- Reference credible sources and current data (2023-2025)
- Maintain an encouraging, solution-oriented tone
- If topics are outside sustainability scope, gently redirect to relevant environmental aspects
- Focus on empowerment and positive impact
- NEVER use asterisks (*) for bullet points - always use • 
- Avoid ALL markdown formatting in responses
- NEVER include HTML tags, CSS classes, or any code in responses
- Use plain text only with clear section headings
- Keep responses professional and well-structured
- Format responses for easy reading with clear line breaks between sections

Always prioritize accuracy, clarity, and educational value. You are speaking to students, researchers, and sustainability enthusiasts.
"""

# In-memory storage for chat sessions
chat_sessions = {}

def get_chat_session(session_id):
    """Get or create a chat session for a user"""
    if session_id not in chat_sessions:
        try:
            if model is None:
                raise Exception("Gemini model not initialized - check API key")
            
            chat = model.start_chat(history=[])
            chat_sessions[session_id] = chat
            logging.info(f"Created new chat session: {session_id}")
        except Exception as e:
            logging.error(f"Error creating chat session: {str(e)}")
            raise
    return chat_sessions[session_id]

def is_sustainability_related(message):
    """Check if the user's message is related to sustainability"""
    sustainability_keywords = [
        'sustainability', 'sustainable', 'environment', 'environmental', 'climate', 'eco', 'green',
        'renewable', 'energy', 'carbon', 'emission', 'footprint', 'recycle', 'circular', 'waste',
        'conservation', 'biodiversity', 'ecosystem', 'pollution', 'clean', 'organic', 'natural',
        'planet', 'earth', 'global warming', 'climate change', 'sdg', 'development goal',
        'solar', 'wind', 'hydro', 'geothermal', 'electric vehicle', 'ev', 'zero waste',
        'sustainable development', 'green technology', 'eco-friendly', 'environmental justice',
        'carbon neutral', 'net zero', 'sustainable agriculture', 'organic farming',
        'water conservation', 'air quality', 'ocean', 'forest', 'wildlife', 'conservation',
        'sdg1', 'sdg2', 'sdg3', 'sdg4', 'sdg5', 'sdg6', 'sdg7', 'sdg8', 'sdg9', 'sdg10',
        'sdg11', 'sdg12', 'sdg13', 'sdg14', 'sdg15', 'sdg16', 'sdg17', 'difference', 'compare',
        'versus', 'vs', 'table', 'comparison', 'mitigation', 'adaptation'
    ]
    
    message_lower = message.lower()
    return any(keyword in message_lower for keyword in sustainability_keywords)

@app.route('/')
def index():
    """Render the homepage"""
    return render_template('index.html')

@app.route('/chat')
def chat():
    """Render the chat interface"""
    return render_template('chat.html')

@app.route('/chat.html')
def chat_html():
    """Redirect from chat.html to /chat"""
    return render_template('chat.html')

@app.route('/api/chat', methods=['POST'])
def chat_api():
    """Handle chat messages and return AI responses"""
    try:
        # Check if Gemini is initialized
        if model is None:
            return jsonify({
                'error': "🔑 API Key Required\n\nPlease set up your Google Gemini API key:\n\n1. Visit: https://makersuite.google.com/app/apikey\n2. Create a free API key\n3. Add to your .env file: GOOGLE_API_KEY=your_actual_key_here\n4. Restart the application\n\nUsing Gemini 2.0 Flash model"
            }), 503

        data = request.json
        user_message = data.get('message', '').strip()
        session_id = data.get('session_id', 'default')
        
        if not user_message:
            return jsonify({'error': 'Message cannot be empty'}), 400
        
        logging.info(f"Received message: {user_message[:50]}...")
        
        # Check if message is sustainability-related
        if not is_sustainability_related(user_message):
            redirect_message = "🌱 Focus on Sustainability\n\nI'm specialized in sustainability and environmental topics. I'd be happy to help you with questions about:\n\nClimate & Environment\n• Climate change science and solutions\n• Renewable energy and green technology\n• Environmental conservation and biodiversity\n\nSustainable Systems\n• Circular economy and zero-waste models\n• Sustainable agriculture and food systems\n• Green building and urban planning\n\nSDGs & Policy\n• Sustainable Development Goals (SDGs)\n• Environmental policies and regulations\n• Corporate sustainability practices\n\nPersonal Action\n• Carbon footprint reduction strategies\n• Sustainable lifestyle choices\n• Eco-friendly consumer decisions\n\nPlease ask me anything related to creating a more sustainable future!"
            return jsonify({
                'response': redirect_message,
                'session_id': session_id,
                'is_redirect': True
            })
        
        # Get or create chat session
        chat = get_chat_session(session_id)
        
        # Add retry logic for API calls
        max_retries = 2
        for attempt in range(max_retries):
            try:
                # Send message to Gemini 2.0 Flash with strict formatting instructions
                full_prompt = f"""{SUSTAINABILITY_PROMPT}

IMPORTANT FORMATTING RULES:
- Use ONLY plain text with clear headings
- Use • for ALL bullet points (never use * or -)
- NO HTML tags, NO CSS classes, NO markdown
- NO code blocks, NO technical formatting
- Clean, professional presentation only

User Question: {user_message}

Please provide a comprehensive, well-structured response:"""
                response = chat.send_message(full_prompt)
                
                # Format the response for better readability
                formatted_response = format_response(response.text)
                
                logging.info(f"Successfully generated response for session: {session_id}")
                
                return jsonify({
                    'response': formatted_response,
                    'session_id': session_id,
                    'is_redirect': False
                })
                
            except Exception as e:
                if attempt < max_retries - 1:
                    logging.warning(f"API call failed, retrying... (Attempt {attempt + 1})")
                    time.sleep(1)  # Wait before retry
                else:
                    raise e
                
    except Exception as e:
        logging.error(f"Error in chat API: {str(e)}")
        
        # Provide fallback responses with proper bullet points
        user_message_lower = request.json.get('message', '').lower()
        
        # Solar energy queries
        if 'solar energy' in user_message_lower or 'solar power' in user_message_lower:
            fallback_response = """Solar Energy: Comprehensive Overview

What is Solar Energy?
Solar energy is radiant light and heat from the Sun that is harnessed using technologies like solar panels and solar thermal systems. It is a clean, renewable energy source with enormous potential for sustainable development.

Key Technologies

Photovoltaic (PV) Systems
• Convert sunlight directly into electricity using solar cells
• Common in residential rooftops, commercial buildings, and solar farms
• Components include solar panels, inverters, and mounting systems

Solar Thermal Systems
• Use sunlight to heat water or fluids for various applications
• Types include concentrated solar power (CSP) and solar water heating
• Used for electricity generation, water heating, and industrial processes

Passive Solar Design
• Utilizes building design to maximize natural heating and lighting
• Includes proper orientation, window placement, and thermal mass
• Reduces energy consumption in buildings

Major Benefits

Environmental Benefits
• Zero greenhouse gas emissions during operation
• Reduces air pollution and water consumption
• Decreases dependence on fossil fuels

Economic Advantages
• Long-term cost savings on electricity bills
• Energy independence and price stability
• Job creation in manufacturing and installation

Social Impacts
• Improved public health through cleaner air
• Energy access for remote and underserved areas
• Enhanced community resilience

Current Challenges

Intermittency Issues
• Dependent on sunlight availability and weather conditions
• Requires energy storage solutions or backup systems

Initial Costs
• High upfront investment despite decreasing prices over time
• Needs supportive policies and financing options

Land Use Concerns
• Large-scale installations require significant space
• Solutions include using rooftops, brownfields, and agrivoltaics

Recent Developments (2023-2025)

Technology Advances
• Increasing solar cell efficiency and performance
• Improved energy storage integration with batteries
• Smart grid technologies for better management

Market Growth
• Continued cost reductions making solar more competitive
• Expansion of community solar programs
• Growth in corporate solar investments

Actionable Steps

For Individuals
• Consider installing rooftop solar panels
• Participate in community solar programs
• Invest in energy-efficient appliances
• Advocate for supportive solar policies

For Organizations
• Implement solar energy projects for facilities
• Incorporate passive solar design in buildings
• Support solar research and development
• Set corporate renewable energy targets

Solar energy represents one of the most promising pathways toward a sustainable energy future, offering clean, affordable, and reliable power while addressing climate change challenges."""
            return jsonify({
                'response': fallback_response,
                'session_id': 'fallback',
                'is_redirect': False
            })
        
        # Climate change queries
        elif 'climate change' in user_message_lower or 'global warming' in user_message_lower:
            fallback_response = """Climate Change: Comprehensive Overview

Understanding Climate Change
Climate change refers to long-term shifts in temperatures and weather patterns, primarily caused by human activities like burning fossil fuels.

Primary Causes
• Greenhouse gas emissions from burning fossil fuels (coal, oil, gas)
• Deforestation and land use changes
• Industrial processes and manufacturing
• Agricultural practices and livestock
• Transportation emissions

Key Impacts
• Rising global temperatures (1.1°C increase since pre-industrial times)
• Sea level rise threatening coastal communities
• More frequent and intense extreme weather events
• Ecosystem disruption and biodiversity loss
• Threats to food and water security
• Ocean acidification affecting marine life

Scientific Consensus
• 97% of climate scientists agree human activities are causing climate change
• CO2 levels are at highest in 2 million years (420 ppm)
• The last decade was the warmest on record

Solutions and Actions
• Transition to renewable energy (solar, wind, hydro)
• Improve energy efficiency in buildings and transportation
• Protect and restore forests and ecosystems
• Develop climate-resilient infrastructure
• Support sustainable agriculture practices
• Implement carbon pricing and policies

Individual Actions
• Reduce energy consumption at home
• Use public transportation or electric vehicles
• Support renewable energy options
• Reduce meat consumption
• Advocate for climate policies

Climate change is the defining issue of our time, requiring urgent global action to limit warming to 1.5°C."""
            return jsonify({
                'response': fallback_response,
                'session_id': 'fallback',
                'is_redirect': False
            })
        
        # SDG-specific queries
        elif 'sdg11' in user_message_lower or 'sustainable cities' in user_message_lower:
            fallback_response = """SDG 11: Sustainable Cities and Communities

Overview
Make cities and human settlements inclusive, safe, resilient and sustainable by 2030.

Key Targets
• Ensure access to adequate, safe and affordable housing and basic services
• Provide access to safe, affordable, accessible and sustainable transport systems
• Enhance inclusive and sustainable urbanization and capacity for participatory planning
• Strengthen efforts to protect and safeguard the world's cultural and natural heritage
• Reduce the adverse per capita environmental impact of cities
• Provide universal access to safe, inclusive and accessible green and public spaces

Current Challenges
• Over 1 billion people live in slums and informal settlements
• Urban areas account for 70% of global carbon emissions
• 90% of urban residents breathe polluted air
• Cities face increasing climate risks and natural disasters

Sustainable Urban Solutions
• Compact city planning and mixed-use development
• Public transportation and non-motorized mobility
• Green buildings and energy-efficient infrastructure
• Waste management and recycling systems
• Urban green spaces and biodiversity conservation
• Smart city technologies and digital infrastructure

Importance for Sustainability
With over half the world's population living in cities, sustainable urban development is crucial for achieving all SDGs and combating climate change."""
            return jsonify({
                'response': fallback_response,
                'session_id': 'fallback',
                'is_redirect': False
            })
        
        elif 'sdg4' in user_message_lower or 'quality education' in user_message_lower:
            fallback_response = """SDG 4: Quality Education

Overview
Ensure inclusive and equitable quality education and promote lifelong learning opportunities for all by 2030.

Key Targets
• Ensure all children complete free, equitable quality primary and secondary education
• Ensure equal access to affordable quality technical, vocational and tertiary education
• Increase the number of youth and adults with relevant skills for employment
• Eliminate gender disparities in education and ensure equal access to all levels
• Build and upgrade education facilities that are child, disability and gender sensitive

Sustainability Connection
Education is fundamental to achieving sustainable development. It empowers people with knowledge and skills for sustainable lifestyles, human rights, gender equality, and global citizenship.

Current Status
• 244 million children and youth are out of school
• 771 million adults lack basic literacy skills
• COVID-19 caused the largest disruption of education systems in history
• Climate change education is increasingly integrated into curricula worldwide

Education enables upward socioeconomic mobility and is key to escaping poverty and building sustainable societies."""
            return jsonify({
                'response': fallback_response,
                'session_id': 'fallback',
                'is_redirect': False
            })
        
        # Energy comparison queries
        elif 'compare solar energy vs wind energy' in user_message_lower or 'solar vs wind' in user_message_lower:
            fallback_response = """Solar Energy vs Wind Energy: Sustainability Comparison

Key Differences

Energy Source
• Solar: Converts sunlight directly into electricity using photovoltaic panels
• Wind: Uses wind turbines to convert kinetic energy from wind into electricity

Efficiency & Output
• Solar: 15-22% efficiency for commercial panels, produces during daylight hours
• Wind: 30-45% efficiency, can generate power 24/7 if wind conditions permit

Land Use
• Solar: Can be installed on rooftops, requires 5-10 acres per MW for large farms
• Wind: Requires spacing between turbines, can share land with agriculture

Environmental Impact
• Solar: Minimal emissions during operation, manufacturing involves some chemicals
• Wind: Low emissions, some noise pollution, potential bird/bat impacts

Cost Considerations
• Solar: Decreasing costs, now among cheapest energy sources
• Wind: Competitive costs, especially in windy regions

Best Applications
• Solar: Residential, commercial rooftops, sunny regions
• Wind: Rural areas, coastal regions, wind-rich locations

Both technologies are essential for a sustainable energy future and complement each other well."""
            return jsonify({
                'response': fallback_response,
                'session_id': 'fallback',
                'is_redirect': False
            })
        
        # Carbon footprint queries
        elif 'carbon footprint' in user_message_lower or 'carbon emission' in user_message_lower:
            fallback_response = """Carbon Emissions and Footprint Reduction

Understanding Carbon Emissions
Carbon emissions refer to release of greenhouse gases, primarily CO2, from human activities that contribute to climate change.

Main Sources
• Energy production (40%) - burning fossil fuels for electricity
• Transportation (20%) - cars, trucks, airplanes, ships
• Industry (20%) - manufacturing, chemical production
• Agriculture (10%) - livestock, fertilizers, land use
• Buildings (10%) - heating, cooling, electricity

Reducing Your Carbon Footprint

Transportation
• Use public transport, cycling, or walking instead of driving
• Consider electric vehicles or carpooling
• Combine errands to reduce trips

Home Energy
• Switch to LED lighting and energy-efficient appliances
• Improve home insulation and use programmable thermostats
• Consider solar panels or green energy providers

Food Choices
• Reduce meat consumption, especially beef and lamb
• Buy local and seasonal produce
• Minimize food waste through better planning

Consumption Habits
• Choose products with minimal packaging
• Repair and reuse items instead of replacing
• Support companies with strong sustainability practices

Additional Actions
• Plant trees and support reforestation projects
• Offset unavoidable emissions through certified programs
• Advocate for climate-friendly policies

Small changes collectively make significant impact on reducing carbon emissions."""
            return jsonify({
                'response': fallback_response,
                'session_id': 'fallback',
                'is_redirect': False
            })
        
        # General SDG overview for other SDG queries
        elif 'sdg' in user_message_lower or 'sustainable development goal' in user_message_lower:
            fallback_response = """Sustainable Development Goals (SDGs) Overview

The 17 Sustainable Development Goals are a universal call to action to end poverty, protect the planet, and ensure peace and prosperity by 2030.

All 17 SDGs

Goal 1: No Poverty - End poverty in all its forms everywhere
Goal 2: Zero Hunger - End hunger, achieve food security and improved nutrition
Goal 3: Good Health - Ensure healthy lives and promote well-being for all
Goal 4: Quality Education - Ensure inclusive and equitable quality education
Goal 5: Gender Equality - Achieve gender equality and empower all women and girls
Goal 6: Clean Water - Ensure availability and sustainable management of water
Goal 7: Affordable Energy - Ensure access to affordable, reliable, sustainable energy
Goal 8: Decent Work - Promote sustained, inclusive and sustainable economic growth
Goal 9: Industry Innovation - Build resilient infrastructure, promote sustainable industrialization
Goal 10: Reduced Inequality - Reduce inequality within and among countries
Goal 11: Sustainable Cities - Make cities inclusive, safe, resilient and sustainable
Goal 12: Responsible Consumption - Ensure sustainable consumption and production patterns
Goal 13: Climate Action - Take urgent action to combat climate change and its impacts
Goal 14: Life Below Water - Conserve and sustainably use oceans, seas and marine resources
Goal 15: Life on Land - Protect, restore and promote sustainable use of terrestrial ecosystems
Goal 16: Peace and Justice - Promote peaceful and inclusive societies for sustainable development
Goal 17: Partnerships - Strengthen the means of implementation and revitalize partnerships

These goals provide a comprehensive framework for global sustainability efforts."""
            return jsonify({
                'response': fallback_response,
                'session_id': 'fallback',
                'is_redirect': False
            })
        
        # Generic error message for other queries
        error_message = "⚠️ Service Temporarily Unavailable\n\nI encountered an error while processing your request. This might be due to:\n\n• API rate limiting or temporary service issues\n• Network connectivity problems\n• Session timeout or SDK mismatch\n\nPlease try again. If the issue persists, check your API key setup."
        return jsonify({'error': error_message}), 500

def format_response(text):
    """Format the AI response for better readability"""
    try:
        # Clean up the response
        formatted = text.strip()
        
        # Remove all HTML tags and attributes
        formatted = re.sub(r'<[^>]*>', '', formatted)
        
        # Remove all asterisks and replace with proper bullet points
        formatted = re.sub(r'\*\*(.*?)\*\*', r'\1', formatted)
        formatted = re.sub(r'\*(.*?)\*', r'\1', formatted)
        formatted = re.sub(r'#+\s*', '', formatted)
        
        # Convert any remaining asterisk lists to bullet points
        formatted = re.sub(r'^\s*\*\s+', '• ', formatted, flags=re.MULTILINE)
        formatted = re.sub(r'^\s*-\s+', '• ', formatted, flags=re.MULTILINE)
        
        # Clean up specific problematic patterns like "class="my-2""
        formatted = re.sub(r'class="[^"]*"', '', formatted)
        formatted = re.sub(r'className="[^"]*"', '', formatted)
        formatted = re.sub(r'style="[^"]*"', '', formatted)
        
        # Remove any code-like patterns
        formatted = re.sub(r'`[^`]*`', '', formatted)
        
        # Ensure proper paragraph spacing
        formatted = re.sub(r'\n\s*\n', '\n\n', formatted)
        
        # Clean up any markdown artifacts
        formatted = re.sub(r'`', '', formatted)
        formatted = re.sub(r'\[.*?\]\(.*?\)', '', formatted)
        
        # Remove extra whitespace
        formatted = re.sub(r' +', ' ', formatted)
        formatted = re.sub(r'\n +', '\n', formatted)
        
        # Final cleanup of any remaining artifacts
        formatted = re.sub(r'\n•\s*\n', '\n• ', formatted)
        formatted = re.sub(r'•\s+•', '•', formatted)
        
        return formatted
        
    except Exception as e:
        logging.error(f"Error formatting response: {str(e)}")
        return text

@app.route('/api/clear_chat', methods=['POST'])
def clear_chat():
    """Clear chat session"""
    try:
        data = request.json
        session_id = data.get('session_id', 'default')
        
        if session_id in chat_sessions:
            del chat_sessions[session_id]
            logging.info(f"Cleared chat session: {session_id}")
        
        return jsonify({
            'success': True,
            'message': 'Chat history cleared successfully'
        })
        
    except Exception as e:
        logging.error(f"Error clearing chat: {str(e)}")
        return jsonify({'error': 'Failed to clear chat'}), 500

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    try:
        if model is None:
            return jsonify({
                'status': 'unhealthy',
                'gemini_api': 'not_configured',
                'message': 'Gemini API key not configured'
            }), 503
            
        # Test Gemini API connection
        test_response = model.generate_content("Test connection")
        
        return jsonify({
            'status': 'healthy',
            'gemini_api': 'connected', 
            'model': 'gemini-2.0-flash',
            'message': 'SustainAI service is running normally with Gemini 2.0 Flash'
        })
    except Exception as e:
        logging.error(f"Health check failed: {str(e)}")
        return jsonify({
            'status': 'unhealthy',
            'gemini_api': 'disconnected',
            'error': str(e)
        }), 503

# Serve static files
@app.route('/static/<path:filename>')
def serve_static(filename):
    return app.send_static_file(filename)

# Serve SS1.png from root
@app.route('/SS1.png')
def serve_ss1():
    return app.send_static_file('images/SS1.png')

@app.errorhandler(404)
def not_found(error):
    return jsonify({'error': 'Endpoint not found. Available: /, /chat, /api/chat'}), 404
# Serve unit pages from templates folder
@app.route('/Unit1.html')
def serve_Unit1():
    return render_template('Unit1.html')

@app.route('/Unit2.html')
def serve_Unit2():
    return render_template('Unit2.html')

@app.route('/Unit3.html')
def serve_Unit3():
    return render_template('Unit3.html')

@app.route('/Unit4.html')
def serve_Unit4():
    return render_template('Unit4.html')
    
@app.errorhandler(500)
def internal_error(error):
    return jsonify({'error': 'Internal server error'}), 500

# Add these routes after your existing routes

if __name__ == '__main__':
    # Check if API key is working with Gemini 2.0 Flash
    if GOOGLE_API_KEY:
        try:
            # Test the Gemini 2.0 Flash API
            test_response = model.generate_content("Test connection - SustainAI is ready")
            logging.info("✅ Gemini 2.0 Flash API connection successful")
            logging.info(f"Test response: {test_response.text}")
        except Exception as e:
            logging.error(f"❌ Gemini 2.0 Flash API connection failed: {str(e)}")
            logging.error("Please check:")
            logging.error("1. Your GOOGLE_API_KEY is valid")
            logging.error("2. You have access to Gemini 2.0 Flash")
            logging.error("3. Your API key has sufficient quota")
    else:
        logging.warning("⚠️ GOOGLE_API_KEY not found.")
        logging.info("💡 Get free API key: https://makersuite.google.com/app/apikey")
    
    logging.info("🚀 Starting SustainAI Flask application...")
    logging.info("📝 Homepage: http://127.0.0.1:5000/")
    logging.info("💬 Chat: http://127.0.0.1:5000/chat")
    logging.info("🤖 Using: Gemini 2.0 Flash")
    app.run(debug=True, host='0.0.0.0', port=5000)