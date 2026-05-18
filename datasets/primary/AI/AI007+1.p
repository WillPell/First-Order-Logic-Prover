% File     : AI007+1
% Domain   : Hand-crafted
% Status   : Theorem

fof(triangle_with_disjunctive_entry, conjecture,
    ( ( ( p | q | r )
      & ( p => goal_step )
      & ( q => goal_step )
      & ( r => goal_step )
      & ( goal_step => mid1 )
      & ( mid1 => mid2 )
      & ( mid2 => mid3 )
      & ( mid3 => goal ) )
   => goal ) ).
