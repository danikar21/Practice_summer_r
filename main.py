import sqlite3
import os


def fuzzy_plurality_vote(results, epsilon=0.5):
    n = len(results)
    if n == 0:
        return None

    support = [0.0] * n
    for i in range(n):
        for j in range(n):
            diff = abs(results[i] - results[j])
            if diff < epsilon:
                support[i] += 1 - (diff / epsilon)

    used = [False] * n
    clusters = []
    for i in range(n):
        if not used[i]:
            new_cluster = [i]
            used[i] = True
            for j in range(i + 1, n):
                if not used[j] and abs(results[i] - results[j]) < epsilon:
                    new_cluster.append(j)
                    used[j] = True
            clusters.append(new_cluster)

    best_cluster = None
    best_support = -1.0
    for cluster in clusters:
        total_support = sum(support[idx] for idx in cluster)
        if total_support > best_support:
            best_support = total_support
            best_cluster = cluster

    if best_cluster:
        winner_values = [results[idx] for idx in best_cluster]
        return sum(winner_values) / len(winner_values)
    return None


def init_db(cursor):
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS algorithm (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            src_code TEXT,
            module_name TEXT,
            func_name TEXT,
            module_pkg TEXT
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS vote_result (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            algorithm_id INTEGER,
            experiment_data_id INTEGER,
            vote_answer REAL,
            FOREIGN KEY (algorithm_id) REFERENCES algorithm(id)
        )
    """)


def get_algorithm_id(cursor, algorithm_name):
    cursor.execute("SELECT id FROM algorithm WHERE name = ?", (algorithm_name,))
    row = cursor.fetchone()
    if row:
        return row[0]
    else:
        cursor.execute("""
            INSERT INTO algorithm (name, src_code, module_name, func_name, module_pkg)
            VALUES (?, ?, ?, ?, ?)
        """, (algorithm_name, "fuzzy_plurality_vote", "main", "fuzzy_plurality_vote", "main"))
        return cursor.lastrowid

def save_vote_result(cursor, algorithm_id, experiment_data_id, vote_answer):
    cursor.execute("""
        INSERT INTO vote_result (algorithm_id, experiment_data_id, vote_answer)
        VALUES (?, ?, ?)
    """, (algorithm_id, experiment_data_id, vote_answer))


def run_experiment(db_path, module_name, experiment_name, epsilon=0.5):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    init_db(cursor)

    algorithm_name = "Нечеткое голосование относительным большинством"
    algorithm_id = get_algorithm_id(cursor, algorithm_name)

    query = """
        SELECT 
            id,
            module_iteration_num,
            version_answer,
            correct_answer
        FROM experiment_data
        WHERE module_name = ? AND experiment_name = ?
        ORDER BY module_iteration_num, id
    """
    cursor.execute(query, (module_name, experiment_name))
    rows = cursor.fetchall()

    if not rows:
        conn.close()
        return {'total': 0, 'errors': 0, 'accuracy': 0.0}

    iterations = {}
    for row_id, iter_num, version_answer, correct_answer in rows:
        if iter_num not in iterations:
            iterations[iter_num] = {
                'results': [],
                'correct': correct_answer,
                'experiment_data_ids': []
            }
        iterations[iter_num]['results'].append(version_answer)
        iterations[iter_num]['experiment_data_ids'].append(row_id)

    total = 0
    errors = 0

    for iter_num, data in iterations.items():
        total += 1
        vote_result = fuzzy_plurality_vote(data['results'], epsilon)

        if vote_result is None:
            errors += 1
            vote_result = 0.0

        if abs(vote_result - data['correct']) >= 0.001:
            errors += 1

        if data['experiment_data_ids']:
            experiment_data_id = data['experiment_data_ids'][0]
            save_vote_result(cursor, algorithm_id, experiment_data_id, vote_result)

    conn.commit()
    conn.close()

    accuracy = ((total - errors) / total * 100) if total > 0 else 0.0
    return {'total': total, 'errors': errors, 'accuracy': accuracy}


def main():
    db_path = "experiment_edu.db"

    if not os.path.exists(db_path):
        print("ОШИБКА: Файл базы данных не найден по пути:", db_path)
        input("Нажмите Enter для выхода...")
        return

    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='experiment_data'")
        if not cursor.fetchone():
            print("ОШИБКА: В базе данных нет таблицы 'experiment_data'")
            print("Проверьте, тот ли файл вы указали.")
            conn.close()
            input("Нажмите Enter для выхода...")
            return
        conn.close()
    except Exception as e:
        print("Ошибка при проверке базы:", e)
        input("Нажмите Enter для выхода...")
        return

    modules = ['Module3', 'Module5', 'Module7', 'Module9', 'Module11']
    experiments = [
        'M3_I10', 'M3_I100', 'M3_I50000',
        'M5_I10', 'M5_I100', 'M5_I50000',
        'M7_I10', 'M7_I100', 'M7_I50000',
        'M9_I10', 'M9_I100', 'M9_I50000',
        'M11_I10', 'M11_I100', 'M11_I50000'
    ]
    epsilon = 0.5

    print("=" * 80)
    print("Результаты эксперимента")
    print("Алгоритм: нечеткое голосование относительным большинством")
    print("Параметр epsilon = {}".format(epsilon))
    print("=" * 80)
    print("{:<12} {:<15} {:>10} {:>10} {:>12}".format(
        "Модуль", "Эксперимент", "Всего", "Ошибок", "Точность %"
    ))
    print("-" * 80)

    for module in modules:
        for exp in experiments:
            if exp.startswith(module.replace('Module', 'M')):
                stats = run_experiment(db_path, module, exp, epsilon)
                print("{:<12} {:<15} {:>10} {:>10} {:>11.2f}%".format(
                    module, exp, stats['total'], stats['errors'], stats['accuracy']
                ))

    print("=" * 80)
    print("Результаты голосования записаны в таблицу vote_result")
    input("Нажмите Enter для выхода...")

if __name__ == "__main__":
    main()