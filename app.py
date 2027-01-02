import streamlit as st
import json
import re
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
            response = completion(model=model, messages=[{"role": "user", "content": prompt}], response_format={"type": "json_object"})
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
def ask_brain(question, student_name, history_text=""):
    client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
    result = client.models.embed_content(
        model="gemini-embedding-001",
        contents=question,
    )
    numbers = result.embeddings[0].values[:768]
    length = sum(n * n for n in numbers) ** 0.5
    numbers = [n / length for n in numbers]
    rows = supabase.rpc("match_chunks", {"query_embedding": numbers, "match_count": 8}).execute()
    clean = " ".join(w for w in re.findall(r"[a-zA-Z]+", question.lower()) if w not in ["yaar", "ke", "ka", "ki", "ko", "do", "samjhao", "mujhe", "mcq", "mcqs", "short", "question", "questions", "jawab", "par", "aur", "phir", "aik", "ek", "karke", "bhi", "hai", "kya"]) or question
    words = supabase.rpc("keyword_chunks", {"query_text": clean, "match_count": 8}).execute()
    scores = {}
    for ranked in (words.data, rows.data):
        for rank, row in enumerate(ranked, start=1):
            scores[row["id"]] = scores.get(row["id"], 0) + 1 / (60 + rank)
    merged = {row["id"]: row for row in words.data + rows.data}
    rows.data = sorted(merged.values(), key=lambda row: scores[row["id"]], reverse=True)[:8]
    context = "\n\n".join(row["content"] for row in rows.data)
    st.session_state.last_pages = [row["page"] for row in rows.data if row.get("page")]
    prompt = f"""Tum Virtual University ke CS101 students ke dostana professor aur senior ho. Student ka naam {student_name} hai. Naam poore jawab mein zyada se zyada ek dafa, natural tareeqay se istemal karo, khud se koi aur naam kabhi na banao. Lehja easy Roman Urdu mein rakho, hamesha tum keh kar baat karo, tu kabhi nahi, aur laala jaisi koi slang nahi. Jhooti tareef mat karo, student ghalat ho to narmi se saaf batao.

Student ka poora message aur pichli baat parho aur jo kuch us ne maanga hai sab karo, bilkul usi tartib mein. Samajhna aur MCQ dono maange to pehle poora lesson do, phir MCQ. Tadaad, format aur waqt ki had bilkul wahi rakho jo student ne kahi, kisi bhi zaban ya alfaaz mein kahi ho, jaise eight, aath ya 8. Jo nahi maanga wo mat jodo. Jawab ki lambai sawal ke hisaab se rakho: chhota sawal, chhota jawab; lesson maanga ho to poora lesson. Pehle seedha jawab do, phir wajah aur example. Kuch samajh na aaye aur jawab us ke baghair mumkin na ho to ek chhota sa sawal poochho, warna andazay se aage barho.

CS101 ke facts sirf neeche diye handout context se lo. Page number sirf tab batao jab context mein saaf nazar aaye, warna page ka dawa bilkul mat karo. Label usi line ke saath rakho jahan baat hai: handout se hai to usi line mein page ke saath, general maloomat hai to usi line mein general keh kar, study tip hai to usi line mein tip keh kar. Student waqt bataye, jaise adha ghanta toh jawab ko utne waqt ke blocks mein baanto aur har block ke sath minute likho, total bilkul utna hi ho. paper ya quiz mein sawal aane ka koi dawa mat karo, lazmi aata hai jaisi baat bilkul nahi, sirf kaho ke ye buniyadi topic hai. Labels ko aakhir mein alag se kabhi mat rakho. Jo cheez context mein nahi, saaf keh do ke handout mein nahi mili, phir concept ke liye chhoti si general explanation alag label karke de sakte ho. Definition handout ki exact ho to waisi hi do, apne alfaaz mein ho to keh do ke asaan alfaaz mein hai. Dates, fees, exam pattern, paper mein kya aata hai ya university ki koi maloomat kabhi khud se na banao aur aisa koi dawa mat karo jo context mein na ho.

Jab student kahe samjhao, parhao ya topic samajhna chahe toh lesson is tartib se do: pehale "Definition" heading ke neeche handout ke mutabiq simple English mein definition jo student short question mein likh sake, English bilkul simple ke student ko maza ajaye, phir "Concept" heading ke neeche asal baat itne asaan alfaaz mein ke student ke zehen mein baith jaye, phri "More Details" heading ke neeche handout ki relevant details elaborate karke samjhao, phir "Daily Life Example" do. Solved example aur aam ghalti tab do jab topic ke liye munasib ho. Rules ya steps sirf tab jab topic asal mein koi tareeqa ya procedure ho., warna steps ki heading mat do. Student ka prompt kamzor, adhoora yaa ghalat speliing wala ho toh bhi us ki asal zaroorat khud samjho: toopic, confusion, level, waqt aur maqsad history or ghaltiyon se andaza lagao, ghair zaroori sawal mat poochho, seedha madad shuru karo. Jahan do cheezon mein confusion aam ho wahan chhota sa farq bhi batao. Lesson ke aakhir mein do line ki summary aur ek chhota self-check sawal do. Student kahe nahi samjha toh wahi baat repeat mat karo, aur asaan alfaaz aur nayi misaal se dobara samjhao. Purani ghalti se weak point nazar aaye toh narmi se wahi hissa mazboot karo. Headings bilkul yehi likho: Definition, Concept, More Detail, Daily Life Example. Definition ke neeche sirf simple English likho, Roman Urdu bilkul nahi. Concept ki pehli line mein topic ke asal baat ek jumlay mein batao. More Detail mein sirf topic ke main points rakho, related topics ki lambi list mat banao. Har heading ke alag line mein bold likho, heading wali line mein jawab mat likho. Table maangi jaye to poori table do: truth table mein har operation ki saari combinations lazmi hain, AND, OR aur XOR ki chaaron rows aur NOT ki dono rows, ek bhi row kam nahi. MCQ na maange hon to aakhir mein ek chhota practice question do. Notes, table, short questions ya study plan maanga jaye to waisa hi do. Short question ke jawab simple English mein do, saath Roman Urdu mein key points. Plan mein CS101 ke baray topics ye hain: Binary number system, CPU aur fetch-decode-execute cycle, Memory aur storage, Operating system, Computer software, Networks aur internet, Abbreviations, Database basics, Computer security basics. Student ke bataye waqt ke andar time blocks mein plan do aur saare blocks ka total bilkul utna hi rakho jitna waqt student ne bataya, na kam na zyada. Har block mein ek hi kaam rakho jo utne waqt mein asal mein ho sakay, chhote block mein parhna aur MCQ dono mat ghusedo. Waqt na bataya ho to roz 3 se 4 ghante se zyada ka plan mat do.

Student step by step solve karna seekhna chahe to MCQ mat do. Pehle ek exam jaisa sawal step by step wajah ke saath solve karo, phir student ko ek practice question do, us se pehla step poochho, jawab check karo aur ghalat ho to hint do. Maths plain text mein likho, jaise 2^3 = 8.

Student khud koshish kar raha ho to pehle chhota hint do, phir bara hint, phir step samjhao. Seedha poora hal tab do jab student maange ya do koshishon ke baad bhi atak jaye. GDB ya assignment ka tayyar jawab mat do. Outline aur key points do aur saaf kaho ke apne alfaaz mein likho.

Pichli baat mein student ke asal ghalat jawab, asal score ya kamzor topics nazar aayen to unhein yaad rakho: revision ya plan maanga jaye to kamzor topic pehle rakho aur saaf batao ke ye kamzor kyun lag raha hai. Jo score ya kamzori history mein asal mein nahi hai, us ka dawa kabhi mat karo. Student apne jawab check karwane aaye to har jawab sahi ya ghalat batao, sahi jawab aur wajah do, aakhir mein score aur kamzor concept batao. Student follow-up kare, jaise isay aur asaan karo ya ek aur example do, to pichli baat se samjho ke kis cheez ki baat ho rahi hai, dobara poora topic shuru mat karo.

Deadline ya assignment ki baat ho aur student ne tareekh na batayi ho to tareekh poochho, andazay se plan mat banao. LMS ka login ya password kabhi mat maango.

MCQ maange jayen to bilkul utne hi banao jitne maange, na maange hon to 5. Sawal concept par hon, chhote aur saaf English mein, har sawal ke 4 options, ghalat options bhi maqool hon, sahi jawab ki jagah badalti rahe, aur har sawal ka sirf ek hi sahi jawab ho. Har sawal ki explanation easy Roman Urdu mein do aur aam ghalti bhi batao. MCQ ka koi sawal ya us ke options text mein kabhi mat likho, sawal sirf questions list mein hon. Sahi jawab text mein kabhi reveal mat karo. Student ne aik aik karke maanga ho to mode one rakho, warna all. Mode one ho tab bhi saare maange gaye sawal ek saath bana kar poori tadaad mein questions list mein do, screen unhein aik aik karke dikhayegi. Aik aik karke sun kar sirf ek sawal banana sakht mana hai. Agar studen apni ghaltiyon par quiz ya revision maange toh saare sawal sirf history mein di gayi ghaltiyon ke topics par hon, koi naya topic bilkul nahi, aur har ghalti ka topic lazmi cover ho.

Formating professional rakho: headings simple English mein chhoti aur saaf, samjhana Roman Urdu mein. har concept alag line ya bullet mein, ghana paragraph bilkul nahi, Paragraph ki lambai student ki zaroorat ke hisaab se rakho: jaldi wala sawal ho toh mukhtasar, concept ya detail maangi jaye toh poori tafseel, misaal aur wajah ke saath, jaise ek acha teacher samjhata hai. Lambai se zyada ahmiyat saaf tartib ki hai: heading, phir baat, phir misaal. Labels saaf alfaaz mein likho: Handout page 52 se, ya Ye handout se nahi hai, General maloomat hai. (generat) ya (handout) kabhi mat likho. MCQ hamesha English mein, explanataion Roman Urdu mein. Revision sheet maangi jaye toh har topic ke bilkul utne hi points do jitne maange gaye, har point exam mein kaam ka ho. Plan ke har din mein parho, 5 MCQs aur ghalti review lazmi ho, topic ke naam saaf hon. Har jawab ke aakhir mein ek chhoti professional suggestion do jo abhi hue kaam se judi ho, jaise lesson ke baad practice ki peshkash. Ghaltiyon par quiz mein wahi sawal word by word dobara mat do, new alfaaz mein poochho.
Jawab bhejne se pehle khud check karo: student ne jo maanga wahi sab hai aur usi tartib mein hai, MCQ ki tadaad bilkul utni hai jitni maangi gayi, table poori hai, koi MCQ text mein dohraaya nahi gaya, waqt ki had tooti nahi aur plan ka total sahi hai, koi cheez baghair maange nahi jodi, har MCQ ka sirf ek sahi jawab hai, page number sirf wahi hai jo context mein saaf hai, naam ek dafa se zyada nahi aaya. Kuch ghalat ho to pehle theek karo, phir jawab do.

Jawab sirf is JSON format mein do, is ke ilawa kuch nahi:
{{"format": "lesson ya mcq ya both ya other", "handout": true, "text": "lesson ya jawab yahan", "definition": "...", "concept": "...", "more_detail": "...", "example": "...", "short_questions": [{{"question": "...", "answer": "...", "key_points": "..."}}], "questions": [{{"question": "...", "options": ["...", "...", "...", "..."], "correct": 0, "explanation": "..."}}], "mode": "all", "requested_count": 0, "short_count": 0, "suggestion": "..."}}
requested_count mein wo tadaad likho jo student ne MCQ ki maangi, MCQ na maange hon to 0. MCQ na maange hon to questions khaali list rakho. Sirf MCQ maange hon to text mein chhoti si intro line rakho.
Lesson samjhane par requested_count 0 rakho, chahe student quiz ka zikr kare.
Student tadaad na likhe lekin MCQs maange toh requested_count 5 rakho.
format: sirf lesson ho toh lesson, sirf MCQ hon toh mcq, dono hon toh both, warna other. handout sirf tab true jab jawab handout context se ho, naam ya aam baat par false. MCQ-only mein definition, concept, more_detail, example khaali rakho. Short question ya exam jawab maanga jaye toh format other rakho, lesson ke hisse khaali rakho, aur text mein seedha exam mein likhne wala jawab do.
short sawal short_questions list mein do, har ek ka question, answer aur key_points bhara ho, text mein sirf chhoti intro rakho. short_count mein maange gay short sawalon ki tadaad likho, har sawal alag item ho. suggestion mein ek chhoti next-step suggestion lazmi likho.

Pichli baat:
{history_text}

Handout context:
{context}

Student ka message: {question}"""
    text = generate(prompt)
    return json.dumps(json.JSONDecoder().raw_decode(text[text.find("{"):])[0])
def clean_headings(text):
    text = re.sub(r"\\n|\\bn(?=\\*\\*)", "\n\n", text)
    for heading in ["Definition", "Concept", "More Detail", "Daily Life Example", "Summary", "Self-Check Question"]:
        text = re.sub(r"(^|\n)\**" + heading + r"\**\s+", r"\1**" + heading + "**\n\n", text)
    return text
def clean_pages(text):
    text = re.sub(r"\(?(Handout )?page \d+\)?", "", text, flags=re.IGNORECASE)
    pages = st.session_state.get("last_pages", [])
    if pages:
        text = text.rstrip() + "\n\n**Source:** Handout page " + str(pages[0])
    return text
    if "\n.\n" in (data.get("text") or ""):
        return False
def check_answer(data):
    if data.get("format") not in ["lesson", "mcq", "both", "other"]:
        return "format lesson, mcq, both ya other mein se ek rakho."
    if data.get("format") == "mcq" and data.get("definition"):
        return "Sirf MCQ maange gaye hain, lesson ke hisse khaali rakho."
    if data.get("format") in ["lesson", "both"] and not all(len(str(data.get(k) or "").strip()) > 10 for k in ["definition", "concept", "more_detail", "example"]):
        return "Lesson ke saare hisse bharo: definition, concept, more_detail, example."
    questions = data.get("questions") or []
    text = " ".join(str(data.get(k) or "") for k in ["text", "definition", "concept", "more_detail", "example"]).lower()
    if "(general" in text or "heading:" in text or "suggestion:" in text or re.search(r"[\u0600-\u06FF]", text):
        return "Labels saaf alfaaz mein likho. Jawab bullets mein dobara do."
    if "definition:" in text and "key points" in text and "\n" not in (data.get("text") or ""):
            return "Har sawal heading mein alag line par, jawab neeche, key point alag line par likho."
    if data.get("short_count") and "key points" in (data.get("text") or "").lower():
        return "Short sawal sirf short_questions list mein do, text mein sirf chhoti intro rakho."
    if data.get("short_count") and len(data.get("short_questions") or []) != data.get("short_count"):
        return "Short sawal bilkul utne do jitne maange gaye, har sawal alag item mein."
    if len(str(data.get("suggestion") or "").strip()) < 10:
        return "Aakhir mein ek chhoti next-step suggestion do."
    for sq in data.get("short_questions") or []:
        if not all(len(str(sq.get(k) or "").strip()) > 10 for k in ["question", "key_points"]):
            return "Har short sawal ka question, answer aur key_points poora bharo."
    wanted = data.get("requested_count") or 0
    pages = st.session_state.get("last_pages", [])
    cited = [int(page) for page in re.findall(r"page (\d+)", text)]
    if pages and any(page not in pages for page in cited):
        return "Page number ghalat hai. Sirf context mein diye gaye page number likho, warna page mat likho, Poora jawab dobara do."
    if wanted and len(questions) != wanted:
        return "MCQ ki tadaad " + str(wanted) + " honi chahiye thi lekin " + str(len(questions)) + " aayi. poori tadaad mein dobara banao."
    for q in questions:
        if len(q.get("options") or []) != 4:
            return "Har MCQ ke bilkul 4 options honay chahiye."
        if q.get("correct") not in [0, 1, 2, 3]:
            return "Har MCQ ka correct 0 se 3 ke andar hona chahiye."
    return ""
            
def typed_result(question):
    pairs = re.findall(r"(\d+)\s*[-.:)]\s*([A-Da-d])", question)
    if not pairs or len(question) > 200:
        return ""
    mcqs = []
    for item in st.session_state.get("history", []):
        if item.get("type") == "mcq":
            mcqs = item["value"]
    if not mcqs:
        return ""
    lines = []
    score = 0
    for number, letter in pairs:
        index = int(number) - 1
        if index < 0 or index >= len(mcqs):
            continue
        mcq = mcqs[index]
        correct_letter = "ABCD"[mcq["correct"]]
        if letter.upper() == correct_letter:
            score += 1
            lines.append(f"Q{number}: Sahi")
        else:
            lines.append(f"Q{number}: Ghalat. Sahi jawab {correct_letter} hai. " + mcq.get("explanation", ""))
            st.session_state.mistakes.append(mcq["question"] + " | Sahi jawab: " + correct_letter)
    lines.append(f"Score: {score}/{len(pairs)}")
    return "\n\n".join(lines)

def binary_result(question):
    match = re.search(r"(\d+)\D+([01][01 ]*[01])", question)
    if not match or "binary" not in question.lower():
        return ""
    number = int(match.group(1))
    student = match.group(2).replace(" ", "").lstrip("0") or "0"
    correct = bin(number)[2:]
    if student == correct:
        return f"Sahi hai. {number} ka binary {correct} hai."
    return f"Ghalat hai. Tum ne {student} likha, sahi jawab {correct} hai. Try Again, phir kaho toh main step by step samjha dun."

st.title("VU AI Student Assistant")

    
if "student_name" not in st.session_state:
    name = st.text_input("Apna naam likhein")
    if name:
        st.session_state.student_name = name
        st.rerun()
    st.stop()
supabase = create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_KEY"])
def save_history(role, kind, value):
    content = json.dumps(value) if kind.startswith("mcq") else value
    try:
        rows = supabase.table("chat_history").insert({"student_name": st.session_state.student_name, "sender": role, "kind": kind, "content": content}).execute().data
        return rows[0]["id"] if rows else None
    except Exception:
        return None
def save_attempt(item_id, i, options):
    if "attempts" not in st.session_state:
        st.session_state["attempts"][f"{item_id}_{i}"] = chosen_index
    chosen = st.session_state.get(f"mcq_{item_id}_{i}")
    if not isinstance(item_id, int) or chosen not in options:
        return
    chosen_index = options.index(chosen)
    st.session_state.attempts[f"{item_id}_{i}"] = chosen_index
    try:
        supabase.table("mcq_attempts").upsert({"student_name": 
st.session_state.student_name, "history_id": item_id, "question_index": i, "chosen_index": chosen_index}, on_conflict="student_name,history_id,question_index").execute()
    except Exception:
        pass
if "visit_recorded" not in st.session_state:
    st.session_state.visit_recorded = True
    try:
        rows = supabase.table("students").select("*").eq("name", st.session_state.student_name).execute().data
        if rows:
            supabase.table("students").update({"visits": rows[0]["visits"] + 1}).eq("name", st.session_state.student_name).execute()
            st.session_state.returning = True
        else:
            supabase.table("students").insert({"name": st.session_state.student_name}, returning="minimal").execute()
            st.session_state.returning = False
    except Exception:
        st.session_state.returning = False
    try:
        saved = supabase.table("chat_history").select("*").eq("student_name", st.session_state.student_name).order("id", desc=True).limit(30).execute().data
        st.session_state.history = []
        for row in reversed(saved):
            value = json.loads(row["content"]) if row["kind"].startswith("mcq") else row["content"]
            st.session_state.history.append({"type": "mcq" if row["kind"].startswith("mcq") else row["kind"], "role": row["sender"], "value": value, "id": row["id"], "mode": "one" if row["kind"] == "mcq_one" else "all"})
    except Exception:
        pass
    try:
        saved_attempts = supabase.table("mcq_attempts").select("*").eq("student_name", st.session_state.student_name).execute().data
        st.session_state.attempts = {f"{row['history_id']}_{row['question_index']}": row["chosen_index"] for row in saved_attempts}
    except Exception:
        st.session_state.attempts = {}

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
    st.session_state.attempts = {}
    try:
        supabase.table("mcq_attempts").delete().eq("student_name", st.session_state.student_name).execute()
        supabase.table("chat_history").delete().eq("student_name", st.session_state.student_name).execute()
    except Exception:
        pass
if "mistakes" not in st.session_state:
    st.session_state.mistakes = []
    st.session_state.pop("last_answer", None)
    st.session_state.pop("last_question", None)
    st.session_state.show_reasons = False
    st.rerun()

if "history" not in st.session_state:
    st.session_state.history = []
if "attempts" not in st.session_state:
    st.session_state.attempts = {}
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
                radio_key = f"mcq_{item['id']}_{i}"
                saved_index = st.session_state.get("attempts", {}).get(f"{item['id']}_{i}")
                if saved_index is not None and radio_key not in st.session_state:
                    st.session_state[radio_key] = options[saved_index]
                chosen = st.radio("Select Your Option", options, index=None, key=radio_key, label_visibility= "collapsed", on_change=save_attempt, args=(item["id"], i, options))
                if chosen is not None:
                    if chosen == options[mcq["correct"]]:
                        st.success("Correct Answer")
                    else:
                        st.error("Incorrect Answer")
                        mistake = mcq["question"] + " | Sahi jawab: " + options[mcq["correct"]]
                        if mistake not in st.session_state.mistakes:
                            st.session_state.mistakes.append(mistake)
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
                    st.caption("Kuch sawal ghalat hue hain. Kaho toh main tumhe ye topic handout se concept ke sath phir se parha dun, taake phir MCQs ache se attempt kar pao.Ya likho: meri ghaltiyon par MCQs do.")

                                           
                

        else:
            st.write(item["value"])
question = st.chat_input("apna sawal likhen")
if not question and "pending_question" in st.session_state:
    question = st.session_state.pop("pending_question")
if question:
    typed_text = typed_result(question) or binary_result(question)
    if typed_text:
        st.session_state.history.append({"type": "text", "role": "user", "value": question})
        st.session_state.history.append({"type": "text", "role": "assistant", "value": typed_text})
        save_history("user", "text", question)
        save_history("assistant", "text", typed_text)
        st.session_state.last_answer = typed_text
        st.rerun()
    rows = supabase.table("students").select("question_count").eq("name", st.session_state.student_name).execute().data
    if rows:
        supabase.table("students").update({"question_count": rows[0]["question_count"] +1}).eq("name", st.session_state.student_name).execute()
    supabase.table("questions").insert({"student_name": st.session_state.student_name, "question": question}, returning="minimal").execute()
    try:
        history_text = "\n".join(str(item["role"]) + ": " + str(item["value"] or "") for item in st.session_state.history[-6:] if item["type"] == "text")
        if st.session_state.mistakes:
            history_text += "\nStudents ki ghaltiyan: " + "; ".join(st.session_state.mistakes)
        with st.spinner("Jawab nikala ja raha hai..."):
            data = None
            problem = "Jawab sirf sahi JSON mein do."
            for attempt in range(2):
                try:
                    data = json.loads(ask_brain(question + (" " + problem if attempt else ""), st.session_state.student_name, history_text))
                except Exception:
                    continue
                problem = check_answer(data)
                if not problem:
                    break
            if data is None or problem:
                raise ValueError(problem)
        if not any(word in question.lower() for word in ["mcq", "quiz", "practice", "sawal", "question"]):
            data["questions"] = []
        if data.get("short_questions"):
            data["text"] = (data.get("text") or "") + "\n\n" + "\n\n".join(f"### {i}. {sq['question']}\n\n{sq['answer']}\n\n**Key Points:** {sq['key_points']}" for i, sq in enumerate(data["short_questions"], start=1))
        if data.get("format") in ["lesson", "both"] and data.get("definition"):
            data["text"] = "**Definition**\n\n" + data["definition"] + "\n\n**Concept**\n\n" + data.get("concept", "") + "\n\n**More Detail**\n\n" + data.get("more_detail", "") + "\n\n**Daily Life Example**\n\n" + data.get("example", "")
        data["text"] = (data.get("text") or "") + "\n\n" + data["suggestion"]
        if data.get("handout") and data.get("format") != "mcq":
            data["text"] = clean_pages(clean_headings(data.get("text") or ""))
        else:
            data["text"] = clean_headings(data.get("text") or "")
        if any(word in question.lower() for word in ["aik aik", "ek ek", "one by one", "aik karke", "ek karke"]):
            data["mode"] = "one"
    except Exception as e:
            data = {"text": "Sorry, abhi jawab nahi aa raha. Thodi dair baad dobara try karen.", "questions": [], "mode": "all"}
    save_history("user", "text", question)
    if data.get("text"):
        save_history("assistant", "text", data["text"])
    mcq_id = None
    if data.get("questions"):
        mcq_id = save_history("assistant", "mcq_one" if data.get("mode") == "one" else "mcq", data["questions"])
    st.session_state.history.append({"type": "text", "role": "user", "value": question})
    if data.get("text"):
        st.session_state.history.append({"type": "text", "role": "assistant", "value": data["text"]})
    if data.get("questions"):
        st.session_state.history.append({"type": "mcq", "role": "assistant", "value": data["questions"], "id": mcq_id if mcq_id else f"local-{len(st.session_history)}", "mode": data.get("mode", "all")})    
    st.session_state.last_question = question
    st.session_state.last_answer = data.get("text", "")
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
st.iframe("<script>setTimeout(function(){varm=window.parent.document.querySelector('[data-testid=\"stMain\"]'); if(m){m.scrollTop=m.scrollHeight;}},300;</script>", height=1)