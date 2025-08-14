window.onload = async () => {
    const container = document.getElementById("questions");
    const answers = [];
  
    // Check for missing sessionStorage data
    const job_role = sessionStorage.getItem("job_role");
    const job_description = sessionStorage.getItem("job_description");
  
    if (!job_role || !job_description) {
      alert("Job role or job description is missing. Please check your session data.");
      console.error("Job role or job description is missing.");
      return;
    }
  
    try {
      // Log the data being sent for debugging purposes
      console.log("Sending request to generate questions:", { job_role, job_description });
  
      // Sending POST request to fetch interview questions
      const res = await fetch("/api/generate-questions", {
        method: "POST",
        headers: {
          "Content-Type": "application/json"
        },
        body: JSON.stringify({ job_role, job_description })
      });
  
      // Check for server response and handle potential errors
      if (!res.ok) {
        const errorData = await res.json();
        console.error("Error response from server:", errorData);
        throw new Error(errorData.error || "Unknown error occurred while fetching questions.");
      }
  
      const data = await res.json();  // Should be structured JSON with interview_rounds
  
      if (data.error) throw new Error(data.error);
  
      const rounds = data.interview_rounds || [];
  
      rounds.forEach((roundObj, roundIndex) => {
        const roundSection = document.createElement("div");
        roundSection.classList.add("round");
  
        const roundTitle = document.createElement("h2");
        roundTitle.textContent = roundObj.round_name || `Round ${roundIndex + 1}`;
        roundSection.appendChild(roundTitle);
  
        (roundObj.questions || []).forEach((questionObj, questionIndex) => {
          const question = questionObj.question;
          const questionId = `answer-${roundIndex}-${questionIndex}`;
  
          const div = document.createElement("div");
          div.classList.add("question-card");
  
          div.innerHTML = `
            <p><strong>Q${questionIndex + 1}:</strong> ${question}</p>
            <textarea rows="4" cols="50" id="${questionId}" placeholder="Type your answer..."></textarea>
            <button class="mic-btn" onclick="startSpeech('${questionId}')">🎤 Speak</button>
          `;
  
          roundSection.appendChild(div);
        });
  
        container.appendChild(roundSection);
      });
  
      // Handle submit
      document.getElementById("submitBtn").addEventListener("click", async () => {
        const allTextareas = document.querySelectorAll("textarea");
        allTextareas.forEach((ta) => {
          const question = ta.previousElementSibling.textContent.replace(/^Q\d+:\s*/, "");
          answers.push({
            question,
            answer: ta.value.trim()
          });
        });
  
        const submitRes = await fetch("/submitInterviewAnswers", {
          method: "POST",
          headers: {
            "Content-Type": "application/json"
          },
          body: JSON.stringify({ answers })
        });
  
        if (submitRes.ok) {
          const result = await submitRes.json();
          // Save feedback data to sessionStorage
          sessionStorage.setItem("feedback", JSON.stringify(result));
          window.location.href = "/feedback";  // Redirect to the feedback page
        } else {
          const submitError = await submitRes.json();
          console.error("Failed to submit answers:", submitError);
          alert("There was an error submitting your answers. Please try again.");
        }
      });
    } catch (error) {
      console.error("Error loading questions:", error);
      container.innerHTML = "<p style='color:red'>Failed to load questions. Please refresh or try again later.</p>";
    }
  };
  
  // Web Speech API for voice input
  function startSpeech(id) {
    const recognition = new (window.SpeechRecognition || window.webkitSpeechRecognition)();
    recognition.lang = 'en-US';
    recognition.start();
  
    recognition.onresult = (event) => {
      const transcript = event.results[0][0].transcript;
      document.getElementById(id).value += " " + transcript;
    };
  
    recognition.onerror = (event) => {
      alert("Speech recognition error: " + event.error);
    };
  }
  
  // For displaying the AI-generated feedback on the feedback page
  if (window.location.pathname === "/feedback") {
    // Retrieve feedback from sessionStorage
    const feedbackData = sessionStorage.getItem("feedback");
  
    if (feedbackData) {
      const feedback = JSON.parse(feedbackData);
  
      const feedbackContainer = document.getElementById("feedback-container");
  
      if (feedback && feedback.feedback && feedback.feedback.length > 0) {
        feedback.feedback.forEach((feedbackItem, index) => {
          const questionDiv = document.createElement("div");
          questionDiv.classList.add("feedback-question");
  
          // Only display feedback if it exists, do not fallback to "N/A" or empty values
          if (feedbackItem.analysis && feedbackItem.summary && feedbackItem.tips && feedbackItem.resources) {
            questionDiv.innerHTML = `
              <p><strong>Q${index + 1}: </strong>${feedbackItem.question}</p>
              <p><strong>Your Answer: </strong>${feedbackItem.user_answer}</p>
              <p><strong>Feedback:</strong></p>
              <ul>
                <li><strong>Grammar Score:</strong> ${feedbackItem.analysis.grammar_score}</li>
                <li><strong>Tone Score:</strong> ${feedbackItem.analysis.tone_score}</li>
                <li><strong>Keyword Usage Score:</strong> ${feedbackItem.analysis.keyword_use_score}</li>
                <li><strong>Structure Score:</strong> ${feedbackItem.analysis.structure_analysis_score}</li>
                <li><strong>Overall Score:</strong> ${feedbackItem.analysis.overall_performance_score}</li>
              </ul>
              <p><strong>Summary:</strong> ${feedbackItem.summary}</p>
              <p><strong>Tips for Improvement:</strong></p>
              <ul>
                ${feedbackItem.tips.map(tip => `<li>${tip}</li>`).join('')}
              </ul>
              <p><strong>Resources:</strong></p>
              <ul>
                ${feedbackItem.resources.map(resource => `<li><a href="${resource}" target="_blank">${resource}</a></li>`).join('')}
              </ul>
            `;
            feedbackContainer.appendChild(questionDiv);
          }
        });
  
        // Display overall performance score if available
        if (feedback.performance_score && feedback.performance_score.overall_performance_score) {
          const performanceScoreDiv = document.getElementById("performance-score");
          performanceScoreDiv.innerHTML = `
            <p><strong>Overall Performance Score:</strong> ${feedback.performance_score.overall_performance_score}</p>
          `;
        }
      } else {
        alert("No valid feedback data found.");
      }
    } else {
      alert("No feedback data found in sessionStorage.");
    }
  }
  