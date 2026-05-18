% File     : AI009+1
% Domain   : Hand-crafted
% Status   : Theorem

fof(three_way_modus_ponens_shared_lemma, conjecture,
    ( ( ! [X] : ( ( prereq(X) & ready(X) ) => goal(X) )
      & prereq(a) & ready(a)
      & prereq(b) & ready(b)
      & prereq(c) & ready(c) )
   => ( goal(a) & goal(b) & goal(c) ) ) ).
