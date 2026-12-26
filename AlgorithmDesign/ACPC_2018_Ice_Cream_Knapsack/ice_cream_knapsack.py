
import heapq


def solve_sorting(n, k, calories, happiness):
    ice_creams = list(zip(calories, happiness))
    ice_creams.sort()

    x = ice_creams[k - 1][0]

    eligible = []

    for calorie, happy in ice_creams:
        if calorie <= x:
            eligible.append(happy)
        else:
            break

    eligible.sort(reverse=True)

    return x, sum(eligible[:k])


def solve_heap(n, k, calories, happiness):
    ice_creams = list(zip(calories, happiness))
    ice_creams.sort()

    x = ice_creams[k - 1][0]

    min_heap = []

    for calorie, happy in ice_creams:
        if calorie > x:
            break

        if len(min_heap) < k:
            heapq.heappush(min_heap, happy)
        elif happy > min_heap[0]:
            heapq.heapreplace(min_heap, happy)

    return x, sum(min_heap)


def main():
    while True:
        choice = input("Choose method (1: Sorting, 2: Min Heap, 0: Exit): ")

        if choice == "0":
            break

        elif choice != "1" and choice != "2":
            print("Invalid number. Try again.")
            continue

        n, k = map(int, input("Enter N and K: ").split())
        calories = list(map(int, input("Enter calories: ").split()))
        happiness = list(map(int, input("Enter happiness: ").split()))

        if choice == "1":
            answer = solve_sorting(n, k, calories, happiness)
        else:
            answer = solve_heap(n, k, calories, happiness)

        print(answer[0], answer[1])


if __name__ == "__main__":
    main()
