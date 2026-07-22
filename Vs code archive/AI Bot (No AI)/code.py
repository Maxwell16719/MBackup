import time

print("Give 2 numbers.")

user_answer = input("First Number: ")
number1 = int(user_answer)
print(number1)
print("Successfully Entered")

user_answer = input("Second Number: ")
number2 = int(user_answer)
print(number2)
print("Successfully Entered")

user_answer = input("Operation: ")

operation = user_answer
print(user_answer)
print("Successfully Entered")

if user_answer == "Addition":
    print(number1 + number2)
if user_answer == "Subtraction":
    print(number1 - number2)
if user_answer == "Multiplication":
    print(number1*number2)
if user_answer == "Division":
    print(number1/number2)
if user_answer not in ["Addition", "Subtraction", "Multiplication", "Division"]:
    print("Re-enter")