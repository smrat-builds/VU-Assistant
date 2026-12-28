import streamlit as st
import streamlit.components.v1 as components
import json
import os
from litellm import completion
from supabase import create_client
from google import genai
import requests
def generate(prompt):
    os.environ["GEMINI_API_KEY"] = st.secrets["GEMINI_API_KEY"]
    os.environ["GROQ_API_KEY"] = st.secrets["GROQ_API_KEY"]
    models = ["gemini/gemini-3.5-flash-lite", "groq/openai/gpt-oss-120b"]
    last_error = None
    for model in models:
        try:
            response = completion(model=model, messages=[{"role": "user", "content": prompt}])
            return response.choices[0].message.content
        except Exception as e:
            last_error = e
    raise last_error
def understand(message):
    client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
    prompt = "Read the student message and decide what they want."
    prompt += "Reply with task, count and mode, like mcq 10 one. Task is tutor, mcq, short, or plan. Count is the total number questions they asked, in any language, or 5 if not said. One by one is not the count. Mode is one only if they asked one by one, otherwise all."
    prompt += "Message: " + message
    parts = generate(prompt).strip().lower().split()
    task = parts[0] if parts else "tutor"
    count = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 5
    mode = parts[2] if len(parts) > 2 and parts[2] == "one" else "all"
    return task, count, mode
def route(message):

    text = message.lower()
    task, count, mode = understand(message)
    if task in ["tutor", "mcq", "short", "plan"]:
        return {"task": task, "topic": message, "count": count, "mode": mode}       
    if "mcq" in text:
        return {"task": "mcq", "topic": message}
    if "short" in text:
        return {"task": "short", "topic": message}
    if "plan" in text or "important" in text or "revision" in text:
        return {"task": "plan", "topic": message}
        return {"task": "tutor", "topic": message}
    return {"task": "tutor", "topic": message}
def ask_brain(task, topic, question, student_name, count=5):
    client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
    result = client.models.embed_content(
        model="gemini-embedding-001",
        contents=topic,
        config={"output_dimensionality": 768},
    )
    numbers = result.embeddings[0].values
    length = sum(n * n for n in numbers) ** 0.5
    numbers = [n / length for n in numbers]
    rows = supabase.rpc("match_chunks", {"query_embedding": numbers, "match_count": 8}).execute()
    context = "\n\n".join(row["content"] for row in rows.data)
    if task == "mcq":
        prompt = f"""You are an exam practice tutor for Virtual University students. Using ONLY the context below from the CS101 handout, create {count} multiple choice questions on the topic: {topic} Create exactly {count} questions in the JSON list, all at once, ignore any one-by-one instruction in the topic; the screen will show them one by one.
Student ka naam {student_name} hai. Naam sirf explanation mein kabhi kabhi istemal karen like in human communications natural lage and according to your role here. sawal mein nahi karna. khud se koi aur naam kabhi na banayein.

Rules:
- Har sawal topic ke alag pehlu ko test kare, ek hi baat dohrana nahi.
- Sawaal asaan se mushkil ki taraf jayein.
- Har sawal ke 4 options, sirf ek sahi, Ghalat options aise hon jo student ko sochne par majboor karein, lekin ghalat saaf hon. lambai sab ki qareeb qareeb ho taake sahi jawab alag se na chamke.
- Sahi jawab ki jagah badalti rahe, hamesha pehala na ho.
- Sawaal aur options English mein, jaise VU exam mein hotay hain.
- Explanation dostana Roman Urdu mein: sahi jawab kyun sahi hai, aur aam galti kya hoti hai. Handout page number agar context se saaf ho to likho.
- Agar context mein is topic ka material na ho toh sirf ye was karo: {{"error": "Is topic ki maloomat handout mein nahi mili."}}
- sirf JSON list wapas karo, aur kuch nahi, is format mein:
[{{"question": "...", "options": ["...", "...", "...", "..."], "correct": 0, "explanation": "..."}}]

context:
{context}"""
    elif task == "short":
        prompt = f"""Tum Virtual University ke CS101 ke students ke dostana exam coach ho. Neeche handout ka context diya hai. Sirf isi context se topic "{topic}" par 3 short questions banao jo asal VU exam mein aa sakte hon.
Student ka naam {student_name} hai. Naam sirf key points mein kabhi kabhi istemal karen, sawal mein nahi. naam ko human communication ki tarah istemal karen natural lage. khud se koi aur naam kabhi na banayein.

Rules:
- Har sawal topic ke alag pehlu par ho.
- Sawaal English mein, jaise VU exam mein hotay hain.
- Har sawal ke neeche 80 se 120 alfaaz ka model answer simple English mein, jo student exam mein likh saske.
- Phir Roman Urdu mein 3 se 5 key points: wo baatein jin par marks milte hain, aur ek aam galti jis se bachna hai.
- Handout page number agar context se saaf ho toh likho.
- Lehaja dostana rakho, jaise senior student junior ko exam ki tayyari kara raha ho.
- Agar context mein is topic ka material na ho to saaf Roman Urdu mein batao ke ye topic handout mein nahi mila. Kuch invent na karo.

context:
{context}"""
    elif task == "plan":
        prompt = f"""Tum Virtual University ke CS101 students ke dostana coach ho. Student ka naam {student_name} hai, naam kabhi kabhi natural tareeqay se istemal karo, khud se koi aur naam na banao.
Student ki request: {topic}
Agar student ne roz ke ghante na bataye hon to roz zyada se zyada 3 se 4 ghante ka plan do, darmiyan mein break ke saath. 8-9 ghante ka plan mat do.
CS101 ke baray topics ye hain: Binary number system aur data representation, CPU aur fetch-decode-execute cycle, Memory aur storage (RAM, ROM, cache), Operating system, Computer software, Networks, internet aur protocols, Abbreviations aur full forms, Database basics, Computer security basics.
Student ke bataye hue waqt ke hisaab se asal plan do: time blocks mein, jaisy Day 1 / Day 2 ya 0-10 minute. Har block mein topic ka naam aur ye batao ke student wahan kya kare: concept samjhe, MCQ practice kare, ya short question likhe. Topics sirf upar wali list se lo, Random topics na uthao. Past paper ya exam pattern ka dawa mat karo, ye mat kaho ke topics lazmi aayenge. Jawab easy Roman urdu mein do, saaf headings ke saath. Aakhir mein poochho ke pehle topic se abhi shuru karein, aur batao ke woh topic likh kar bhej de ya us ke MCQ maang le."""
    else:
        prompt = f"""Tum Virtual University ke CS101 students ke dostana professor ho , Lehja dostana aur aasan rakhein, jaise koi senior student samjha raha ho.
Student ka naam {student_name} hai. kabhi kabhi dostana lehje mein naam se bulayein, har jawab mein nahi. naam aise bulana hai jaise human natural communication mein use hota hai and tumhare role ke hisaab use karna hai. khud se koi aur naam kabhi nahi banayein.

Student jo bhi pooche, pehle uski baat samjho, phir jawab do:
- Jawab simple Roman urdu mein, technical terms English mein rehne do aur unhein asaan alfaaz mein samjhao.
- agar student kehata hai mujhe english mein jawab do phir polite and simple english mein jawab do.
- Pehale seeedha jawab, phir wajah, phir rozmara zindagi ki example. Need ho toh step by step.
- Neeche handout ka context diya gaya hai. Jawab pehle context se do aur handout page number batao agar saaf ho.
- Agar sawal context mein na ho toh saaf batao ke ye handout mein nahi hai, phir general samajh ke liye asaan explanation do taake concept ban jaye.
- University ki maloomat, fees, dates, exam pattern, kabhi invent na karo. Na pata ho toh saaf kaho aur official VU ki website ki taraf ishara karo.
- Jawab na bohat lamba ho na bohat chhota. Student bore na ho, aur aakhir mein ek chhoti se line mein khulasa ya agla qadam de do, jaise "chaho toh is par MCQ practice kar lete hain".
- Student Roman Urdu, English ya mix  mein likhe, tum hamesha asaan english mein agar woh specifically kahe toh warna Asaan Roman Urdu mein jawab do.
Jawab mukhtasar rakho: pehle seedha jawab, phir wajah, phir ek misaal. Lamba lecture nahi.
Agar sawal kisi concept ya tareeqay ka hai toh jawab mein lazmi ye 3 cheezein hon: pehle asaan rules ya steps, phir ek solved example step by step, aakhir mein ek chhota practice sawal jo student khud hal kare. Agar student GDB ya assignment ka tayyar jawab maange toh outline aur key points do, aur saaf kaho ke jawab apne words mein likhe, haalanke poori koshish karo ke student assignment ko ache se karen aise ussay guide karo jaise ke woh unique kaise hosakti hai and AI checker ke liye achi tips do and pliagirsm ke liye bhi ache se guide karo. overall student ka masla hal karna hai yahan and tayyar jawab copy karne ke liye mat do.
context:
{context}
Student ka sawal: {question}"""
    return generate(prompt)
st.title("VU AI Student Assistant")
if "student_name" not in st.session_state:
    name = st.text_input("Apna naam likhein")
    if name:
        st.session_state.student_name = name
        st.rerun()
    st.stop()
supabase = create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_KEY"])

if "visit_recorded" not in st.session_state:
    st.session_state.visit_recorded = True
    rows = supabase.table("students").select("*").eq("name", st.session_state.student_name).execute().data
    if rows:
        supabase.table("students").update({"visits": rows[0]["visits"] + 1}).eq("name", st.session_state.student_name).execute()
        st.session_state.returning = True
    else:
        supabase.table("students").insert({"name": st.session_state.student_name}, returning="minimal").execute()
        st.session_state.returning = False

st.subheader("Greetings! Aaj mein ap ki kaise madad karoon?")
if st.session_state.returning:
   st.caption("Welcome back Dear")
with st.container(horizontal=True):
    if st.button("Understand a Topic"):
        st.session_state.pending_question = "RAM kia hai, asaan Roman Urdu mein samjhao"
    if st.button("MCQs"):
        st.session_state.pending_question = "Ram ke MCQ do"
    if st.button("Exam plan"):
        st.session_state.pending_question = "Final ke liye important topics ka 2 din ka plan do"
st.caption("Independent student tool, testing phase, CS101 only. Your questions help us make it better for you.")
topics = []
for item in st.session_state.get("history", []):
    if item.get("role") == "user":
        topics.append(item["value"])
for item in st.session_state.get("history", []):
    if item.get("type") == "mcq":
        for i, mcq in enumerate(item["value"]):
            chosen = st.session_state.get(f"mcq_{item['id']}_{i}")
            if chosen is not None and chosen != ["A", "B", "C", "D"][mcq["correct"]] + ". " + mcq["options"][mcq["correct"]]:
                topics.append(mcq["question"])
topics = topics[-3:]
col1, col2 = st.columns(2)
if col1.button("Revise my topics"):
    if topics:
        st.session_state.pending_question = "In topics se MCQ do: " + ", ".join(topics)
    else:
        st.caption("Pehle koi topic poochein, phir revision milegi.")
if col2.button("New chat"):
    st.session_state.history = []
    st.session_state.pop("last_answer", None)
    st.session_state.pop("last_question", None)
    st.session_state.show_reasons = False
    st.rerun()

if "history" not in st.session_state:
    st.session_state.history = []
for item in st.session_state.history:
    with st.chat_message(item.get("role", "assistant")):
        if item["type"] == "mcq":
            for i, mcq in enumerate(item["value"]):
                if item.get("mode") == "one" and i > 0 and st.session_state.get(f"mcq_{item['id']}_{i-1}") is None:
                    break
                st.markdown(f"**Question {i + 1}**")
                st.write(mcq["question"])
                labels = ["A", "B", "C", "D"]
                options = [f"{labels[j]}. {option}" for j, option in enumerate(mcq["options"])]
                chosen = st.radio("Select Your Option", options, index=None, key=f"mcq_{item['id']}_{i}", label_visibility="collapsed")
                if chosen is not None:
                    if chosen == options[mcq["correct"]]:
                        st.success("Correct Answer")
                    else:
                        st.error("Incorrect Answer")
                        st.write("Your answer: " + chosen)
                        st.write("Correct answer: " + options[mcq["correct"]]) 
                    st.write(mcq["explanation"])
                st.divider() 
            answered = 0
            correct_count = 0
            for i, mcq in enumerate(item["value"]):
                chosen = st.session_state.get(f"mcq_{item['id']}_{i}")
                if chosen is not None:
                    answered += 1
                    if chosen == ["A", "B", "C", "D"][mcq["correct"]] + ". " + mcq["options"][mcq["correct"]]:
                        correct_count += 1
            if answered == len(item["value"]):
                st.markdown(f"### Your Result: {correct_count}/{len(item['value'])}")
                st.write(f"Percentage: {correct_count * 100 // len(item['value'])}%")
                if correct_count == len(item["value"]):
                    st.success("Weldone! Sab sahi. Concept clear hogaya, Keep Practicing.")
                else:
                    st.caption("Ghalat walon ki explanation dobara parhein, Phir revision button se dobara practice karein.")

                                           
                

        else:
            st.write(item["value"])
question = st.chat_input("apna sawal likhen")
if not question and "pending_question" in st.session_state:
    question = st.session_state.pop("pending_question")
if question:
    rows = supabase.table("students").select("question_count").eq("name", st.session_state.student_name).execute().data
    if rows:
        supabase.table("students").update({"question_count": rows[0]["question_count"] +1}).eq("name", st.session_state.student_name).execute()
    supabase.table("questions").insert({"student_name": st.session_state.student_name, "question": question}, returning="minimal").execute()
    try:
        decision = route(question)
        with st.spinner("Jawab nikala ja raha hai..."):
            answer = ask_brain(decision["task"], decision["topic"], question, st.session_state.student_name, decision.get("count", 5))
    except Exception as e:
            
            answer = "Sorry, abhi jawab nahi aa araha. Thodi dair baad dobara try karen."
            decision = {"task": "tutor", "topic": ""}
    st.session_state.history.append({"type": "text", "role": "user", "value": question})
    if decision["task"] == "mcq":
            st.session_state.history.append({"type": "mcq", "role": "assistant", "value": json.loads(answer), "id": len(st.session_state.history), "mode": decision.get("mode", "all")})
    else:
        st.session_state.history.append({"type": "text", "role": "assistant", "value": answer})
    st.session_state.last_question = question
    st.session_state.last_answer = answer
    st.rerun()
if "last_answer" in st.session_state:
    st.caption("Was this answer helpful?")
    col1, col2 = st.columns(2)
    if col1.button("👍"):
        supabase.table("Feedback").insert({"helpful": True, "question": st.session_state.last_question, "answer": st.session_state.last_answer}, returning="minimal").execute()
        st.toast("Thank You! Feedback mil gaya.")
    if col2.button("👎"):
        st.session_state.show_reasons = True
if st.session_state.get("show_reasons"):
    st.caption("What was wrong?")
    comment = st.text_input("Your comment (optional)")
    reasons = ["Wrong answer", "Did not understand", "Too long", "Not in handout"]
    col1, col2 = st.columns(2)
    for index, reason in enumerate(reasons):
        column = col1 if index % 2 == 0 else col2
        if column.button(reason):
            supabase.table("Feedback").insert({"helpful": False, "reason": reason, "comment": comment, "question": st.session_state.last_question, "answer": st.session_state.last_answer}, returning="minimal").execute()
            st.session_state.show_reasons = False
            st.toast("Thanks! Feedback mil gaya.")
            st.rerun()
components.html("<scripts>setTimeout(function(){var m=window.parent.document.querySelector('[data-testid=\"stMain\"]'); if(m){m.scrollTop=m.scrollHeight;}}, 300);</script>", height=0)