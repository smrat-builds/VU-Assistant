import streamlit as st
import json
from supabase import create_client
from google import genai
import requests
def route(message):
    text = message.lower()
    if "mcq" in text:
        return {"task": "mcq", "topic": message}
    if "short" in text:
        return {"task": "short", "topic": message}
    return {"task": "tutor", "topic": message}
def ask_brain(task, topic, question, student_name):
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
        prompt = f"""You are an exam practice tutor for Virtual University students. Using ONLY the context below from the CS101 handout, create 5 multiple choice questions on the topic: {topic}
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
context:
{context}
Student ka sawal: {question}"""
    response = client.models.generate_content(model="gemini-3.5-flash-lite", contents=prompt)
    return response.text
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
st.write("koi topic samajhna hai, practice karni hai, ya MCQ solve karne hain? Bas neeche likh dein, Roman Urdu mein bhi chalega.")
st.caption("Misaal: RAM kia hai? | RAM ke MCQ do | Operating system ke short question do")
st.caption("Independent student tool, Testing phase: CS101 only. answers from the handout. Your questions help us make it better for you. Please do not share personal information.")
if "history" not in st.session_state:
    st.session_state.history = []
for item in st.session_state.history:
    with st.chat_message(item.get("role", "assistant")):
        if item["type"] == "mcq":
            for i, mcq in enumerate(item["value"]):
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
topics = []
for item in st.session_state.get("history", []):
    if item.get("role") == "user":
        topics.append(item["value"])
topics = topics[-3:]
if st.button("Mere topics ki revision"):
    if topics:
        st.session_state.pending_question = "In topics se MCQ do: " + ", ".join(topics)
    else:
        st.caption("Pehle koi topic poochein, phir revision milegi.")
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
            answer = ask_brain(decision["task"], decision["topic"], question, st.session_state.student_name)
    except Exception as e:
            
            answer = "Sorry, abhi jawab nahi aa araha. Thodi dair baad dobara try karen."
            decision = {"task": "tutor", "topic": ""}
    st.session_state.history.append({"type": "text", "role": "user", "value": question})
    if decision["task"] == "mcq":
            st.session_state.history.append({"type": "mcq", "role": "assistant", "value": json.loads(answer), "id": len(st.session_state.history)})
    else:
        st.session_state.history.append({"type": "text", "role": "assistant", "value": answer})
    st.session_state.last_question = question
    st.session_state.last_answer = answer
    st.rerun()
if "last_answer" in st.session_state:
    st.write("Ye jawab helpful tha?")
    if st.button("👍"):
        supabase.table("Feedback").insert({"helpful": True, "question": st.session_state.last_question, "answer": st.session_state.last_answer}, returning="minimal").execute()
        st.success("Shukriya! Aap ki raaye se assistant behtar hoga.")
    if st.button("👎"):
        st.session_state.show_reasons = True
if st.session_state.get("show_reasons"):
    st.write("Masla kya tha?")
    comment = st.text_input("Apni raaye likhen (ikhtiyari)")
    for reason in ["Jawab galat laga", "Samajh nahi aya", "Bohat lamba tha", "Handout mein nahi tha"]:
        if st.button(reason):
            supabase.table("Feedback").insert({"helpful": False, "reason": reason, "comment": comment, "question": st.session_state.last_question, "answer": st.session_state.last_answer}, returning="minimal").execute()
            st.session_state.show_reasons = False
            st.success("Shukriya! Hum isay behtar Karenge.")

