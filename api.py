from flask import Flask, json, jsonify, request
import requests
import re

app = Flask(__name__)

bilete = 'https://bilete.cinemaeuropa.ro'
TMDB_API_KEY = "c6daf9f074d6d646ec0561eefb70cf59"

def get_movie_links():
    movie_links = []
    r = requests.get(bilete)
    txt = r.text
    while 'btn-buy-tickets" href="' in txt:
        start_index = txt.find('btn-buy-tickets" href="') + len('btn-buy-tickets" href="')
        end_index = txt.find('"', start_index)
        ticket_link = txt[start_index:end_index]
        movie_links.append(ticket_link)
        txt = txt[end_index:]
    return movie_links

def get_movie_poster(movie_title, api_key):
    search_url = "https://api.themoviedb.org/3/search/movie"
    params = {
        "api_key": api_key,
        "query": movie_title
    }
    
    response = requests.get(search_url, params=params)
    data = response.json()
    if data['results']:
        data = data['results'][0]    
        poster_path = data['poster_path']
        if poster_path:
            base_image_url = "https://image.tmdb.org/t/p/w500"
            full_poster_url = f"{base_image_url}{poster_path}"
            
            return full_poster_url
        else:
            return "https://static3.iabilet.ro/img/db/site/00/03/79/00000332194-d67d.png"
    else:
        return "https://static3.iabilet.ro/img/db/site/00/03/79/00000332194-d67d.png"

def get_movie_themes():
    links = get_movie_links()
    themes = []
    order = 1
    for link in links:
        title = None
        date = None
        r = requests.get(bilete + link)
        txt = r.text
        if 'Proiecție specială' in txt or 'proiecte speciala' in txt or 'proiecte-speciala' in txt:
            title = 'Proiectie Speciala'
        else:
            start_index = txt.find('og:title" content="') + len('og:title" content="')
            end_index = txt.find('"', start_index)
            movie_type = txt[start_index:end_index]
            movie_type = movie_type.replace('&amp;', '&')
            title = movie_type.strip()

        start_index = txt.find('og:description" content="') + len('og:description" content="')
        end_index = txt.find(', Cinema Europa', start_index)
        date = txt[start_index:end_index].strip()
        themes.append({'title': title, 'date': date, 'order': order})
        order += 1

    return themes

def classify_movies(num_movies):
    movie_links = get_movie_links()
    movies_so_far = 0 # we dont count special projections
    # num movies without special projections
    movies = {}
    for link in movie_links:
        r = requests.get(bilete + link)
        txt = r.text

        movie_type = None
        movie_name = None
        movie_description = None
        date = None
        time = None

        if 'Proiecție specială' in txt or 'proiecte speciala' in txt or 'proiecte-speciala' in txt:
            movie_type = 'Proiectie Speciala'
        else:
            if num_movies and movies_so_far >= num_movies:
                continue
            movies_so_far += 1
            start_index = txt.find('og:title" content="') + len('og:title" content="')
            end_index = txt.find('"', start_index)
            movie_type = txt[start_index:end_index]
            movie_type = movie_type.replace('&amp;', '&')
            if 'Proiectie' in movie_type: movie_type = 'Proiectie Speciala'

        # get movie names and dates
        while 'ticket-info' in txt:
            start_index = txt.find('ticket-info">') + len('ticket-info">')
            end_index = txt.find('</span>', start_index)
            movie_string = txt[start_index:end_index]
            if 'elev' in movie_string or 'studenti' in movie_string or 'pensionar' in movie_string or 'Abonament' in movie_string:
                txt = txt[end_index:]
                continue
        

            movie_string = movie_string.replace("<span>", "")
            movie_string = movie_string.strip()
            if movie_string == 'Acces General': # unele proiectii speciale au doar 'Acces General' fara nume
                start_index = txt.find('dataLayer.push({"pageData":{"event":') + len('dataLayer.push({"pageData":{"event":')
                end_index = txt.find(',"venue":{"id":', start_index)
                movie_string = txt[start_index:end_index]    
                movie_data = json.loads(movie_string)

                start_index = txt.find('<div class="event-short-desc">') + len('<div class="event-short-desc">')
                end_index = txt.find('</div>', start_index)
                desc = txt[start_index:end_index].strip()

                movies[movie_name] = {
                    "title": movie_data["title"],
                    "description": desc,
                    "dates": [movie_data["start_date"]],
                    "times": [""],
                    "type": movie_type,
                    "image": get_movie_poster(movie_name, TMDB_API_KEY)
                } 
                txt = ""
                continue
                  
            else:
                movie_string = movie_string[:-len(" - Bilet preț întreg")]
                movie_string = movie_string.replace('–', '-')

            if 'Acces general' in movie_string:
                movie_string = movie_string[len("Acces general - "):]
            
            if movie_type != 'Proiectie Speciala':
                try:
                    # date - time - movie name
                    parts = movie_string.split('-', 2)
                    date = parts[0].strip()
                    time = parts[1].strip()
                    movie_name = parts[2].strip()
                except:
                    pattern = r"(.*?)\s+[-\–\—]\s+(\d{2}:\d{2})\s+(.*)"
                    match = re.search(pattern, movie_string)
                    if match:
                        date = match.group(1)
                        time = match.group(2)
                        movie_name = match.group(3)
                        #date, time = [part.strip() for part in date_time.split('-')]
#                try:
                movie_name = movie_name.strip()
                # except Exception as e:
                #     print(e)
                #     print(movie_string)
                #     print(movie_type)
                #     return

                start_index = txt.find(movie_name + ' - Bilet preț întreg</span><p class="notice">') + len(movie_name + ' - Bilet preț întreg</span><p class="notice">')
                end_index = txt.find('</p>', start_index)
                movie_description = txt[start_index:end_index].strip()
                txt = txt[end_index:]
                #if len(movie_description) > 50: movie_description = None
                if "/" in movie_description: movie_description = None 
                        
            else: # e proiecte speicala
                # date - movie name - time
                date = movie_string.split('-')[0]
                movie_name = movie_string.split('-')[1].strip()
                time = movie_string.split('-')[2]

                start_index = txt.find('<div class="event-short-desc">') + len('<div class="event-short-desc">')
                end_index = txt.find('<br>', start_index)
                movie_description = txt[start_index:end_index].strip()
                txt = txt[end_index:]

            time = time.replace('ora', '').strip()
            date = date.strip()
            if movie_name in movies:
                if movies[movie_name]['date'][-1] == date and movies[movie_name]['time'][-1] == time:
                    continue
                else:
                    movies[movie_name]['date'].append(date)
                    movies[movie_name]['time'].append(time)
            else:
                if movie_description == None: movie_description = ""
                movies[movie_name] = {
                    "title": movie_name,
                    "description": movie_description,
                    "dates": [date],
                    "times": [time],
                    "type": movie_type,
                    "image": get_movie_poster(movie_name, TMDB_API_KEY)
                } 
            #movie_name = movie_name.strip()
            # movie = {
            #     "title": movie_name,
            #     "description": movie_description,
            #     "date": date,
            #     "time": time,
            #     "type": movie_type
            # }

    return movies




@app.route('/movies', methods=['GET'])
def get_movies():
    try:
        try:
            num_movies = int(request.args.get('num'))
        except:
            num_movies = None
        return jsonify(list(classify_movies(num_movies).values()))  
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    #return jsonify(classify_movies(num_movies = num_movies))

@app.route('/themes', methods=['GET'])
def get_themes():
    return jsonify(get_movie_themes())

@app.route('/')
def home():
    return "hello world"


if __name__ == '__main__':
    app.run(host="0.0.0.0", port=5000)